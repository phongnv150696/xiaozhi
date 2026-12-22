import axios, { AxiosInstance, AxiosError } from 'axios';
import Cookies from 'js-cookie';

const DEFAULT_LOCAL_API_URL = 'http://localhost:5000';

const resolveApiBaseUrl = () => {
  if (typeof window !== 'undefined') {
    const savedUrl = localStorage.getItem('xiaozhi_backend_url');
    if (savedUrl) {
      return savedUrl;
    }
  }

  const envApiUrl = process.env.NEXT_PUBLIC_API_URL;
  if (envApiUrl) {
    return envApiUrl;
  }

  if (typeof window !== 'undefined' && window.location.protocol === 'https:') {
    return window.location.origin;
  }

  return DEFAULT_LOCAL_API_URL;
};

const getStoredRefreshToken = () => {
  let refreshToken = Cookies.get('refresh_token');
  if (!refreshToken && typeof window !== 'undefined') {
    refreshToken = localStorage.getItem('refresh_token') || undefined;
  }
  return refreshToken;
};

const clearStoredAuth = () => {
  Cookies.remove('auth_token');
  Cookies.remove('refresh_token');
  Cookies.remove('user_email');
  if (typeof window !== 'undefined') {
    localStorage.removeItem('auth_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user_email');
  }
};

const storeAuth = (token: string, email: string, refreshToken?: string) => {
  Cookies.set('auth_token', token, { expires: 1 });
  Cookies.set('user_email', email, { expires: 30 });
  if (refreshToken) {
    Cookies.set('refresh_token', refreshToken, { expires: 30 });
  }
  if (typeof window !== 'undefined') {
    localStorage.setItem('auth_token', token);
    localStorage.setItem('user_email', email);
    if (refreshToken) {
      localStorage.setItem('refresh_token', refreshToken);
    }
  }
};

class ApiClient {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: resolveApiBaseUrl(),
      // Send the API domain's Cloudflare Access session cookie on CORS requests.
      withCredentials: true,
      headers: {
        'Content-Type': 'application/json',
        'ngrok-skip-browser-warning': 'true',
      },
    });

    // Request interceptor to add auth token
    this.client.interceptors.request.use(
      (config) => {
        let token: string | undefined = Cookies.get('auth_token');
        if (!token && typeof window !== 'undefined') {
          const localToken = localStorage.getItem('auth_token');
          if (localToken) {
            token = localToken;
          }
        }
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    // Response interceptor to handle errors
    this.client.interceptors.response.use(
      (response) => response,
      async (error: AxiosError) => {
        const originalRequest = error.config as any;
        const requestUrl = originalRequest?.url || '';

        if (error.response?.status === 401 && !originalRequest?._retry && !requestUrl.includes('/api/auth/')) {
          const refreshToken = getStoredRefreshToken();
          if (refreshToken) {
            originalRequest._retry = true;
            try {
              const refreshResponse = await this.client.post('/api/auth/refresh', {
                refresh_token: refreshToken,
              });
              storeAuth(
                refreshResponse.data.token,
                refreshResponse.data.email,
                refreshResponse.data.refresh_token
              );
              originalRequest.headers = originalRequest.headers || {};
              originalRequest.headers.Authorization = `Bearer ${refreshResponse.data.token}`;
              return this.client(originalRequest);
            } catch {
              // Fall through to clear stale auth below.
            }
          }

          clearStoredAuth();
          if (typeof window !== 'undefined') {
            const currentPath = window.location.pathname;
            if (currentPath !== '/login' && currentPath !== '/login.html') {
              const isCapacitor = window.location.origin.startsWith('http://localhost') && !window.location.port;
              window.location.href = isCapacitor ? '/login.html' : '/login';
            }
          }
        }
        return Promise.reject(error);
      }
    );
  }

  // Auth endpoints
  async login(email: string, password: string) {
    const response = await this.client.post('/api/auth/login', { email, password });
    if (response.data.token) {
      storeAuth(response.data.token, response.data.email, response.data.refresh_token);
    }
    return response.data;
  }

  async register(email: string, password: string, full_name?: string) {
    const response = await this.client.post('/api/auth/register', {
      email,
      password,
      full_name,
    });
    if (response.data.token) {
      storeAuth(response.data.token, response.data.email, response.data.refresh_token);
    }
    return response.data;
  }

  async getCurrentUser() {
    const response = await this.client.get('/api/auth/me');
    return response.data;
  }

  async getUsageLimits() {
    const response = await this.client.get('/api/users/usage-limits');
    return response.data;
  }

  async changePassword(old_password: string, new_password: string) {
    const response = await this.client.post('/api/auth/change-password', {
      old_password,
      new_password,
    });
    return response.data;
  }

  async logout() {
    const refreshToken = getStoredRefreshToken();
    await this.client.post('/api/auth/logout', { refresh_token: refreshToken }).catch(() => undefined);
    clearStoredAuth();
  }

  // Search endpoints
  async search(
    query: string,
    options?: {
      model?: string;
      dataset?: string;
      mode?: string;
      history?: Array<{ role: 'user' | 'assistant'; content: string }>;
    }
  ) {
    const response = await this.client.post('/api/search', {
      query,
      model: options?.model || '',
      dataset: options?.dataset || '',
      mode: options?.mode || 'auto',
      history: options?.history || [],
    });
    return response.data;
  }

  async getSearchHistory() {
    const response = await this.client.get('/api/search/history');
    return response.data;
  }

  // Document endpoints
  async getDocuments() {
    const response = await this.client.get('/api/documents');
    return response.data;
  }

  async getSuggestedQuestions() {
    const response = await this.client.get('/api/documents/suggested-questions');
    return response.data;
  }

  async getRagMode() {
    const response = await this.client.get('/api/settings/rag-mode');
    return response.data;
  }

  async saveRagMode(rag_mode: boolean) {
    const response = await this.client.post('/api/settings/rag-mode', { rag_mode });
    return response.data;
  }

  async getDocumentStats() {
    const response = await this.client.get('/api/documents/stats');
    return response.data;
  }

  async uploadDocument(file: File) {
    const formData = new FormData();
    formData.append('file', file);
    const response = await this.client.post('/api/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }

  async deleteDocument(docId: string) {
    const response = await this.client.delete(`/api/documents/${docId}`);
    return response.data;
  }

  // Vector index endpoints
  async rebuildVectorIndex() {
    const response = await this.client.post('/api/vector/rebuild');
    return response.data;
  }

  async syncVectorIndex() {
    const response = await this.client.post('/api/vector/sync');
    return response.data;
  }

  // Admin endpoints
  async getDashboardStats() {
    const response = await this.client.get('/api/admin/dashboard');
    return response.data;
  }

  async getSystemLogs() {
    const response = await this.client.get('/api/admin/logs');
    return response.data;
  }

  async getUsers() {
    const response = await this.client.get('/api/admin/users');
    return response.data;
  }

  async updateUserStatus(userId: string, status: "active" | "pending" | "blocked") {
    const response = await this.client.post(`/api/admin/users/${userId}/status`, { status });
    return response.data;
  }

  async deleteUser(userId: string) {
    const response = await this.client.delete(`/api/admin/users/${userId}`);
    return response.data;
  }

  // Health check
  async healthCheck() {
    const response = await this.client.get('/api/health');
    return response.data;
  }

  // Hardware/ESP32 status
  async getHardwareStatus() {
    const response = await this.client.get('/api/hardware/status');
    return response.data;
  }

  async registerDevice(deviceId: string, ipAddress: string, deviceType: string, firmwareVersion: string) {
    const response = await this.client.post('/api/devices/register', {
      device_id: deviceId,
      ip_address: ipAddress,
      device_type: deviceType,
      firmware_version: firmwareVersion
    });
    return response.data;
  }

  async getDeviceConfig(deviceId: string) {
    const response = await this.client.get(`/api/devices/config/${encodeURIComponent(deviceId)}`);
    return response.data;
  }

  async saveDeviceConfig(deviceId: string, config: Record<string, unknown>) {
    const response = await this.client.post(`/api/devices/config/${encodeURIComponent(deviceId)}`, { config });
    return response.data;
  }

  // Model configuration endpoints
  async getModelConfig() {
    const response = await this.client.get('/api/settings/model');
    return response.data;
  }

  async getAvailableModels() {
    const response = await this.client.get('/api/settings/available-models');
    return response.data;
  }

  async saveModelConfig(model: string, apiKey?: string) {
    const response = await this.client.post('/api/settings/model', {
      model,
      api_key: apiKey || '',
    });
    return response.data;
  }

  async getTtsVoiceConfig() {
    const response = await this.client.get('/api/settings/tts-voice');
    return response.data;
  }

  async getAudioFiles() {
    const response = await this.client.get('/api/audio/list');
    return response.data;
  }

  async saveTtsVoice(voice: string, provider?: string) {
    const response = await this.client.post('/api/settings/tts-voice', { voice, provider });
    return response.data;
  }

  async getBillingWallet() {
    const response = await this.client.get('/api/billing/wallet');
    return response.data;
  }

  async getBillingPlans() {
    const response = await this.client.get('/api/billing/plans');
    return response.data;
  }

  async topupCredit(packageId: string) {
    const response = await this.client.post('/api/billing/topup', { package_id: packageId });
    return response.data;
  }

  async downgradePlan() {
    const response = await this.client.post('/api/billing/downgrade');
    return response.data;
  }

  async createPayment(packageId: string, gateway: string) {
    const response = await this.client.post('/api/billing/payments/create', {
      package_id: packageId,
      gateway,
    });
    return response.data;
  }

  async confirmMockPayment(orderId: string, signature: string) {
    const response = await this.client.post('/api/billing/payments/mock-ipn', {
      order_id: orderId,
      signature,
    });
    return response.data;
  }

  async getPaymentStatus(orderId: string) {
    const response = await this.client.get(`/api/billing/payments/status/${encodeURIComponent(orderId)}`);
    return response.data;
  }
}

export const api = new ApiClient();
export default api;
