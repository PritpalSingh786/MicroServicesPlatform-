import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { ME, LOGIN, LOGOUT } from "../graphql/operations";
import { ensureCsrf, gql, refreshSession, setAccessToken } from "../services/api";

// restore the session on page load from the refresh cookie
export const restoreSession = createAsyncThunk("auth/restoreSession", async () => {
  await refreshSession();
  return (await gql(ME)).me.user;
});

// errors keep message + server-side field errors so forms can show them
export const loginUser = createAsyncThunk("auth/login", async ({ userId, password }, { rejectWithValue }) => {
  try {
    await ensureCsrf();
    const data = await gql(LOGIN, { i: { userId, password, platform: "web" } });
    setAccessToken(data.login.access);
    return data.login.user;
  } catch (e) {
    return rejectWithValue({ message: e.message, fields: e.fields || {} });
  }
});

// drop the token + user locally (used by logout, server push and dead sessions)
export const endSession = (message = "") => (dispatch) => {
  setAccessToken(null);
  dispatch(sessionCleared(message));
};

export const logoutUser = createAsyncThunk("auth/logout", async (_, { dispatch }) => {
  try { await gql(LOGOUT, { i: { platform: "web" } }); } catch { /* clear locally anyway */ }
  dispatch(endSession());
});

const authSlice = createSlice({
  name: "auth",
  initialState: { user: null, loading: true, notice: "" },
  reducers: {
    sessionCleared(state, action) {
      state.user = null;
      state.notice = action.payload || "";
    },
  },
  extraReducers: (b) => {
    b.addCase(restoreSession.fulfilled, (s, a) => { s.user = a.payload; s.loading = false; })
      .addCase(restoreSession.rejected, (s) => { setAccessToken(null); s.loading = false; })
      .addCase(loginUser.fulfilled, (s, a) => { s.user = a.payload; s.notice = ""; });
  },
});

export const { sessionCleared } = authSlice.actions;
export default authSlice.reducer;
