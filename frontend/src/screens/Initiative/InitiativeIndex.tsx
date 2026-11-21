// /initiatives/:initiativeId on its own goes where Home's Open goes (HOM-09): the form if no map is
// stored, otherwise Overview.
import { Navigate, useOutletContext } from "react-router";
import type { HomeEntry } from "../../api/client";
import { openPath } from "../Home/homeModel";

export function InitiativeIndex() {
  const entry = useOutletContext<HomeEntry>();
  return <Navigate to={openPath(entry)} replace />;
}
