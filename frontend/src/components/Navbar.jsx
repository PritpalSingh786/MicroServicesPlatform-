import { useAuth } from "../hooks/useAuth";

export default function Navbar() {
  const { user, logout } = useAuth();
  return (
    <header className="nav">
      <strong>Microservices Platform</strong>
      {user && (
        <span>
          {user.userId} <button className="link" onClick={logout}>Logout</button>
        </span>
      )}
    </header>
  );
}
