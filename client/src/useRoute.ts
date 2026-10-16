import { useCallback, useEffect, useState } from "react";

/** Where the player is, kept in the URL hash so a reload resumes from server state. */
export type Route =
  | { view: "library" }
  | { view: "universe"; slug: string }
  | { view: "game"; id: number };

function parse(hash: string): Route {
  const [, kind, value] = hash.replace(/^#/, "").split("/");
  if (kind === "universe" && value) return { view: "universe", slug: decodeURIComponent(value) };
  if (kind === "game" && value && Number.isInteger(Number(value))) return { view: "game", id: Number(value) };
  return { view: "library" };
}

function format(route: Route): string {
  if (route.view === "universe") return `#/universe/${encodeURIComponent(route.slug)}`;
  if (route.view === "game") return `#/game/${route.id}`;
  return "#/";
}

export function useRoute(): [Route, (r: Route) => void] {
  const [route, setRoute] = useState(() => parse(window.location.hash));

  useEffect(() => {
    const onChange = () => setRoute(parse(window.location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const navigate = useCallback((r: Route) => {
    window.location.hash = format(r);
  }, []);

  return [route, navigate];
}
