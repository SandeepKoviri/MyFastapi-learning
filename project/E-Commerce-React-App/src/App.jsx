import Navbar from "./components/Navbar";
import AppRoutes from "./routes/AppRoutes";
import { useState } from "react";

function getStoredUser() {
  try {
    const raw = localStorage.getItem("user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    localStorage.removeItem("user");
    return null;
  }
}

function App() {
  const [user, setUser] = useState(getStoredUser);

  function handleSetUser(nextUser) {
    if (nextUser) {
      localStorage.setItem("user", JSON.stringify(nextUser));
    } else {
      localStorage.removeItem("user");
    }
    setUser(nextUser);
  }

  function handleLogout() {
    handleSetUser(null);
  }

  return (
    <>
      <Navbar user={user} onLogout={handleLogout} />
      <main>
        <AppRoutes user={user} setUser={handleSetUser} onLogout={handleLogout} />
      </main>
    </>
  );
}

export default App;
