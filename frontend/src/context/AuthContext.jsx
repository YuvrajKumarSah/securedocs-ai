import { createContext, useContext, useEffect, useState } from "react";

import { apiRequest } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() =>
    localStorage.getItem("access_token"),
  );

  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadUser() {
      if (!token) {
        setUser(null);
        setLoading(false);
        return;
      }

      try {
        const currentUser = await apiRequest("/auth/me", {}, token);

        setUser(currentUser);
      } catch {
        localStorage.removeItem("access_token");
        setToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    }

    loadUser();
  }, [token]);

  async function login(email, password) {
    const response = await apiRequest("/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email,
        password,
      }),
    });

    const accessToken = response.access_token;

    if (!accessToken) {
      throw new Error("Login response did not contain access_token.");
    }

    localStorage.setItem("access_token", accessToken);
    setToken(accessToken);

    const currentUser = await apiRequest("/auth/me", {}, accessToken);

    setUser(currentUser);

    return currentUser;
  }

  
async function register(name, email, password) {
  return await apiRequest("/auth/register", {
    method: "POST",
    body: JSON.stringify({
      full_name: name,
      email,
      password,
    }),
  });
}


  function logout() {
    localStorage.removeItem("access_token");
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
