export interface AuthUser {
  email: string;
}

export interface AuthSession {
  accessToken: string;
  tokenType: string;
  expiresAt: string;
  refreshExpiresAt: string;
  user: AuthUser;
}

export interface AuthSessionApiResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  refresh_expires_at: string;
  user: AuthUser;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
}
