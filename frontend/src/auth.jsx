import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, session } from "./api";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(session.user);
  const [expired, setExpired] = useState(false);

  useEffect(() => {
    const onExpire = () => {
      setUser(null);
      setExpired(true);
    };
    window.addEventListener("session-expired", onExpire);
    // Validate a stored token on load so stale sessions don't linger.
    if (session.token)
      api("/auth/me")
        .then((u) => setUser(u))
        .catch(() => {});
    return () => window.removeEventListener("session-expired", onExpire);
  }, []);

  const login = useCallback(async (role, identifier, secret) => {
    const r = await api("/auth/login", { method: "POST", body: { role, identifier, secret } });
    session.save(r.access_token, r.user);
    setExpired(false);
    setUser(r.user);
    return r.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST" });
    } catch {
      /* ignore */
    }
    session.clear();
    setUser(null);
  }, []);

  return <AuthCtx.Provider value={{ user, login, logout, expired }}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);
