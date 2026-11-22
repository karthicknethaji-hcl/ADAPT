import type { ReactNode } from "react";
import { BrowserRouter, Route, Routes } from "react-router";
import { InitiativesProvider } from "./initiatives/InitiativesProvider";
import { CataloguePage } from "./screens/catalogue/CataloguePage";
import { DecidePage } from "./screens/Decide/DecidePage";
import { DeliverPage } from "./screens/Deliver/DeliverPage";
import { DeliverablesPage } from "./screens/Deliverables/DeliverablesPage";
import { DesignPage } from "./screens/Design/DesignPage";
import { DiscoverPage } from "./screens/Discover/DiscoverPage";
import { FramePage } from "./screens/Frame/FramePage";
import { HomeScreen } from "./screens/Home/HomeScreen";
import { InitiativeIndex } from "./screens/Initiative/InitiativeIndex";
import { InitiativeRoute } from "./screens/Initiative/InitiativeRoute";
import { NewInitiativePage } from "./screens/Initiative/NewInitiativePage";
import { NotFound } from "./screens/NotFound/NotFound";
import { OverviewPage } from "./screens/Overview/OverviewPage";
import { ShellRoute } from "./shell";
import { ToastProvider } from "./ui";

/** What every screen needs above it: toasts, and the list of initiatives the shell shares. */
export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <ToastProvider>
      <InitiativesProvider>{children}</InitiativesProvider>
    </ToastProvider>
  );
}

/** Every route of the app. Tests render these inside a MemoryRouter. */
export function AppRoutes() {
  return (
    <Routes>
      <Route element={<ShellRoute />}>
        <Route index element={<HomeScreen />} />
        <Route path="initiatives/new" element={<NewInitiativePage />} />
        <Route path="initiatives/:initiativeId" element={<InitiativeRoute />}>
          <Route index element={<InitiativeIndex />} />
          <Route path="frame" element={<FramePage />} />
          <Route path="discover" element={<DiscoverPage />} />
          <Route path="design" element={<DesignPage />} />
          <Route path="overview" element={<OverviewPage />} />
          <Route path="decide" element={<DecidePage />} />
          <Route path="deliver" element={<DeliverPage />} />
          <Route path="deliverables" element={<DeliverablesPage />} />
          <Route path="*" element={<NotFound />} />
        </Route>
        <Route path="catalogue" element={<CataloguePage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProviders>
        <AppRoutes />
      </AppProviders>
    </BrowserRouter>
  );
}
