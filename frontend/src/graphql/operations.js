const UPLOAD = "id userId title description images imageUrls createdAt";

export const CSRF = `query { csrfToken { csrfToken } }`;
export const ME = `query { me { msg deviceId platform user { id userId email } } }`;
export const REGISTER = `mutation($i: RegisterInput!) { register(input: $i) { success message userId email } }`;
export const LOGIN = `mutation($i: LoginInput!) { login(input: $i) { access user { id userId email } } }`;
export const REFRESH = `mutation($i: TokenInput!) { refreshToken(input: $i) { access } }`;
export const LOGOUT = `mutation($i: TokenInput!) { logout(input: $i) { success message } }`;
export const FORGOT = `mutation($i: ForgotPasswordInput!) { forgotPassword(input: $i) { success message } }`;

export const ALL_UPLOADS = `query { allUploads { ${UPLOAD} } }`;
export const MY_UPLOADS = `query { myUploads { ${UPLOAD} } }`;
export const CREATE_UPLOAD = `mutation($title: String!, $description: String, $uploadedImages: [Upload!]) {
  createUpload(title: $title, description: $description, uploadedImages: $uploadedImages) { success message upload { ${UPLOAD} } } }`;
export const UPDATE_UPLOAD = `mutation($id: ID!, $title: String, $description: String, $uploadedImages: [Upload!]) {
  updateUpload(id: $id, title: $title, description: $description, uploadedImages: $uploadedImages) { success message upload { ${UPLOAD} } } }`;
export const DELETE_UPLOAD = `mutation($id: ID!) { deleteUpload(id: $id) { success message } }`;

export const LOGOUT_SUB = `subscription($token: String!) { logoutNotification(token: $token) { type message action } }`;
