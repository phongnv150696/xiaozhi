import { create } from 'zustand';
import Cookies from 'js-cookie';
import { api } from '@/lib/api';

export interface UsageLimits {
  plan: string;
  role: string;
  is_unlimited: boolean;
  daily_limit: number;
  daily_used: number;
  daily_remaining: number;
  is_limit_reached: boolean;
  reset_time: string;
  reset_seconds: number;
  reset_formatted: string;
  reset_clock: string;
}

interface User {
  email: string;
  fullName?: string;
  role?: string;
  authenticated: boolean;
  billing?: {
    plan: string;
    balance_usd: number;
    total_topup_usd: number;
  };
  usage_limits?: UsageLimits;
}

interface AuthStore {
  user: User | null;
  isAuthenticated: boolean;
  setUser: (user: User | null) => void;
  logout: () => void;
  checkAuth: () => boolean;
}

export const useAuthStore = create<AuthStore>((set, get) => ({
  user: null,
  isAuthenticated: false,
  setUser: (user) => set({ user, isAuthenticated: !!user }),
  logout: () => {
    Cookies.remove('auth_token');
    Cookies.remove('refresh_token');
    Cookies.remove('user_email');
    if (typeof window !== 'undefined') {
      localStorage.removeItem('auth_token');
      localStorage.removeItem('refresh_token');
      localStorage.removeItem('user_email');
    }
    set({ user: null, isAuthenticated: false });
  },
  checkAuth: () => {
    let token = Cookies.get('auth_token');
    let email = Cookies.get('user_email');
    if (!token && typeof window !== 'undefined') {
      token = localStorage.getItem('auth_token') || undefined;
    }
    if (!email && typeof window !== 'undefined') {
      email = localStorage.getItem('user_email') || undefined;
    }
    if (token && email) {
      set({
        user: { email, authenticated: true },
        isAuthenticated: true,
      });
      api.getCurrentUser().then((res) => {
        set({
          user: {
            email: res.email,
            fullName: res.full_name,
            role: res.role,
            authenticated: true,
            billing: res.billing,
            usage_limits: res.usage_limits,
          },
        });
      }).catch((err) => {
        console.error('Failed to load full user profile:', err);
      });
      return true;
    }
    set({ user: null, isAuthenticated: false });
    return false;
  },
}));

interface SearchResult {
  title: string;
  content: string;
  source: string;
  score: number;
}

interface SearchStore {
  query: string;
  results: SearchResult[];
  isLoading: boolean;
  error: string | null;
  setQuery: (query: string) => void;
  setResults: (results: SearchResult[]) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  clearResults: () => void;
}

export const useSearchStore = create<SearchStore>((set) => ({
  query: '',
  results: [],
  isLoading: false,
  error: null,

  setQuery: (query) => set({ query }),
  setResults: (results) => set({ results, error: null }),
  setLoading: (isLoading) => set({ isLoading }),
  setError: (error) => set({ error, isLoading: false }),
  clearResults: () => set({ results: [], query: '', error: null }),
}));

interface UiStore {
  ragMode: boolean;
  selectedDataset: string;
  setRagMode: (enabled: boolean) => void;
  setSelectedDataset: (dataset: string) => void;
}

export const useUiStore = create<UiStore>((set) => ({
  ragMode: true,
  selectedDataset: '',
  setRagMode: (ragMode) => set({ ragMode }),
  setSelectedDataset: (selectedDataset) => set({ selectedDataset }),
}));
