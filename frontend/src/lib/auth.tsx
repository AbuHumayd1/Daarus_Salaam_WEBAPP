import {createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode} from 'react';
import {apiConfigured, get, getToken, post, setToken, setUnauthorisedHandler, type User} from './api';

type AuthState = {
  user: User | null;
  loading: boolean;
  signIn: (email: string, password: string, remember: boolean) => Promise<User>;
  signOut: () => Promise<void>;
  can: (permission: string) => boolean;
};
const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({children}: {children: ReactNode}) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(apiConfigured && !!getToken());

  useEffect(() => {
    setUnauthorisedHandler(() => { setToken(null); setUser(null); });
    return () => setUnauthorisedHandler(null);
  }, []);
  useEffect(() => {
    if (!apiConfigured || !getToken()) return;
    let cancelled = false;
    get<User>('/auth/me').then(u => { if (!cancelled) setUser(u); }).catch(() => { if (!cancelled) setToken(null); }).finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  const signIn = useCallback(async (email: string, password: string, remember: boolean) => {
    const result = await post<{token: string; user: User}>('/auth/login', {email, password}, {auth: false});
    setToken(result.token, remember);
    setUser(result.user);
    return result.user;
  }, []);
  const signOut = useCallback(async () => {
    try { await post('/auth/logout'); } catch { /* the token is dropped locally regardless */ }
    setToken(null);
    setUser(null);
  }, []);
  const value = useMemo<AuthState>(() => ({user, loading, signIn, signOut, can: p => !!user?.permissions.includes(p)}), [user, loading, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside <AuthProvider>');
  return context;
}
