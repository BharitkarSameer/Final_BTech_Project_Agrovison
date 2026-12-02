import { Outlet } from "react-router-dom";
import { AppHeader, SiteFooter } from "./SiteChrome";

export default function AppFrame() {
  return (
    <div className="site">
      <AppHeader />
      <main className="app-main">
        <Outlet />
      </main>
      <SiteFooter />
    </div>
  );
}
