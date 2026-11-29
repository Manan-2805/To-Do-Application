import client from "./client";

export interface User {
  id: string;
  username: string;
  created_at: string;
  updated_at: string;
}

export const logout = (): Promise<{ message: string }> => {
  return client.post<{ message: string }>("/auth/logout");
};

export const getMe = (): Promise<User> => {
  return client.get<User>("/auth/me");
};
