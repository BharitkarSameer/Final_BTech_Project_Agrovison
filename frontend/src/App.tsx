import { useEffect } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Assistant from "./Assistant";
import AppFrame from "./AppFrame";
import CropPage from "./CropPage";
import DataPage from "./DataPage";
import Farm from "./Farm";
import Health from "./Health";
import Home from "./Home";
import News from "./News";
import Recommend from "./Recommend";

export default function App() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0); // braces matter: newer browsers return a promise here, and React would call it as a cleanup
  }, [pathname]);
  return (
    <>
    <Routes>
      <Route path="/" element={<Home />} />
      <Route element={<AppFrame />}>
        <Route path="/farm" element={<Farm />} />
        <Route path="/recommend" element={<Recommend />} />
        <Route path="/crop/:district/:season/:crop" element={<CropPage />} />
        <Route path="/data" element={<DataPage />} />
        <Route path="/news" element={<News />} />
        <Route path="/health" element={<Health />} />
        {/* Includes /yield and /yields from the first version. */}
        <Route path="*" element={<Navigate to="/recommend" replace />} />
      </Route>
    </Routes>
    <Assistant />
    </>
  );
}
