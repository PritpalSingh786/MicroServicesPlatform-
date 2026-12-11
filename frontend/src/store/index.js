import { configureStore } from "@reduxjs/toolkit";
import { setAuthLostHandler } from "../services/api";
import authReducer, { sessionCleared } from "./authSlice";
import uploadsReducer from "./uploadsSlice";

export const store = configureStore({
  reducer: { auth: authReducer, uploads: uploadsReducer },
});

// any API call that ends in a dead session (password changed elsewhere, refresh failed, ...) logs the user out
// (api.js already dropped the access token before calling this)
setAuthLostHandler((message) => store.dispatch(sessionCleared(message)));
