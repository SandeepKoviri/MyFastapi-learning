import { Navigate } from "react-router-dom";

function ProtectedRoute({ user, children }) {
  let currentUser = user;
  if (!currentUser) {
    try {
      const raw = localStorage.getItem("user");
      currentUser = raw ? JSON.parse(raw) : null;
    } catch {
      currentUser = null;
    }
  }

  if (!currentUser) {
    return <Navigate to="/login" replace />;
  }

  return children;
}

export default ProtectedRoute;