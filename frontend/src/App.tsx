import { BrowserRouter, Route, Routes } from "react-router";
import { CataloguePage } from "./screens/catalogue/CataloguePage";
import { HomePlaceholder } from "./screens/Home/HomePlaceholder";
import { NotFound } from "./screens/NotFound/NotFound";
import { ShellRoute } from "./shell";
import { ToastProvider } from "./ui";

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <Routes>
          <Route element={<ShellRoute />}>
            <Route index element={<HomePlaceholder />} />
            <Route path="catalogue" element={<CataloguePage />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </ToastProvider>
    </BrowserRouter>
  );
}
