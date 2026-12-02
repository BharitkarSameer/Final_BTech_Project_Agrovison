import { Route, Routes } from "react-router-dom";
import AppFrame from "./AppFrame";
import Health from "./Health";
import Home from "./Home";
import Recommend from "./Recommend";
import YieldPage from "./YieldPage";
import YieldsCompare from "./YieldsCompare";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route element={<AppFrame />}>
        <Route path="/recommend" element={<Recommend />} />
        <Route path="/yield" element={<YieldPage />} />
        <Route path="/yields" element={<YieldsCompare />} />
        <Route path="/health" element={<Health />} />
      </Route>
    </Routes>
  );
}
