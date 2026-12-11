import { useCallback, useEffect, useMemo } from "react";
import { useDispatch, useSelector } from "react-redux";
import { createClient } from "graphql-ws";
import { LOGOUT_SUB, ME } from "../graphql/operations";
import { WS_URL, getAccessToken, gql } from "../services/api";
import { endSession, loginUser, logoutUser, restoreSession } from "../store/authSlice";

// same API as before (user, loading, notice, login, logout) but the state now lives in Redux
export function useAuth() {
  const dispatch = useDispatch();
  const { user, loading, notice } = useSelector((s) => s.auth);

  const login = useCallback(async (userId, password) => {
    const res = await dispatch(loginUser({ userId, password }));
    if (loginUser.rejected.match(res)) {
      throw Object.assign(new Error(res.payload?.message || res.error.message), { fields: res.payload?.fields });
    }
  }, [dispatch]);

  const logout = useCallback(() => dispatch(logoutUser()), [dispatch]);

  return useMemo(() => ({ user, loading, notice, login, logout }), [user, loading, notice, login, logout]);
}

// keeps the session alive: restores it on load, listens for server-side logout, re-checks it periodically
export function AuthProvider({ children }) {
  const dispatch = useDispatch();
  const userId = useSelector((s) => s.auth.user?.id);

  useEffect(() => { dispatch(restoreSession()); }, [dispatch]);

  // server push: "you were logged out" via GraphQL subscription; reconnects with a fresh token if the socket drops
  useEffect(() => {
    if (!userId) return undefined;
    let stopped = false;
    let timer;
    let dispose = () => {};
    const client = createClient({ url: WS_URL, retryAttempts: 0 });
    const retry = () => { if (!stopped) timer = setTimeout(connect, 5000); };
    function connect() {
      const token = getAccessToken();
      if (!token) return retry();
      dispose = client.subscribe(
        { query: LOGOUT_SUB, variables: { token } },
        {
          next: ({ data }) => data?.logoutNotification.type === "LOGOUT" && dispatch(endSession(data.logoutNotification.message)),
          error: (e) => { console.warn("logout subscription error", e); retry(); },
          complete: retry,
        },
      );
    }
    connect();
    return () => { stopped = true; clearTimeout(timer); dispose(); client.dispose(); };
  }, [userId, dispatch]);

  // safety net if the socket is down: re-check the session on tab focus and every 30s
  // (a dead session -> refresh fails -> auto logout via the auth-lost handler in the store)
  useEffect(() => {
    if (!userId) return undefined;
    const check = () => { if (document.visibilityState === "visible") gql(ME).catch(() => {}); };
    const timer = setInterval(check, 30000);
    document.addEventListener("visibilitychange", check);
    window.addEventListener("focus", check);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
      window.removeEventListener("focus", check);
    };
  }, [userId]);

  return children;
}
