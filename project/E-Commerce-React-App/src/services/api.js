import axios from "axios";

const api = axios.create({
  baseURL: "http://127.0.0.1:8005",
});

api.interceptors.request.use((config) => {
  try {
    const raw = localStorage.getItem("user");
    const user = raw ? JSON.parse(raw) : null;
    if (user?.access_token) {
      config.headers.Authorization = `Bearer ${user.access_token}`;
    }
  } catch {
    // Ignore malformed localStorage entries
  }
  return config;
});

export default api;