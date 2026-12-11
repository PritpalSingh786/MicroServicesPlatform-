import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { ALL_UPLOADS, CREATE_UPLOAD, DELETE_UPLOAD, MY_UPLOADS, UPDATE_UPLOAD } from "../graphql/operations";
import { gql, gqlUpload } from "../services/api";
import { sessionCleared } from "./authSlice";

export const fetchUploads = createAsyncThunk("uploads/fetch", async (tab) => {
  const data = await gql(tab === "all" ? ALL_UPLOADS : MY_UPLOADS);
  return data.allUploads || data.myUploads;
});

export const createUpload = createAsyncThunk("uploads/create", async ({ title, description, files }) => {
  const { createUpload: res } = await gqlUpload(CREATE_UPLOAD, { title, description }, files);
  return res.upload;
});

// title + description (+ new images, which replace the old ones) in one request
export const updateUpload = createAsyncThunk("uploads/update", async ({ id, title, description, files }) => {
  const { updateUpload: res } = await gqlUpload(UPDATE_UPLOAD, { id, title, description }, files);
  return res.upload;
});

export const deleteUpload = createAsyncThunk("uploads/delete", async (id) => {
  await gql(DELETE_UPLOAD, { id });
  return id;
});

const initialState = { tab: "all", items: [], error: "" };

const uploadsSlice = createSlice({
  name: "uploads",
  initialState,
  reducers: {
    setTab(state, action) { state.tab = action.payload; },
  },
  extraReducers: (b) => {
    b.addCase(fetchUploads.fulfilled, (s, a) => {
      if (a.meta.arg !== s.tab) return; // stale response from a tab the user already left
      s.items = a.payload;
      s.error = "";
    })
      .addCase(fetchUploads.rejected, (s, a) => {
        if (a.meta.arg !== s.tab) return;
        s.error = a.error.message;
      })
      .addCase(updateUpload.fulfilled, (s, a) => {
        s.items = s.items.map((x) => (x.id === a.payload.id ? a.payload : x));
      })
      .addCase(deleteUpload.fulfilled, (s, a) => {
        s.items = s.items.filter((x) => x.id !== a.payload);
      })
      // logged out -> don't keep the previous user's posts around
      .addCase(sessionCleared, () => initialState);
  },
});

export const { setTab } = uploadsSlice.actions;
export default uploadsSlice.reducer;
