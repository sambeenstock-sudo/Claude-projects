import { useRoute } from "./useRoute.ts";
import { UniverseLibrary } from "./components/UniverseLibrary.tsx";
import { UniverseDossier } from "./components/UniverseDossier.tsx";
import { GameScreen } from "./components/GameScreen.tsx";

export function App() {
  const [route, navigate] = useRoute();

  return (
    <div className="app">
      <header className="masthead">
        <a href="#/" className="wordmark">Multiverse RPG</a>
      </header>
      <main>
        {route.view === "library" && <UniverseLibrary onOpen={(slug) => navigate({ view: "universe", slug })} />}
        {route.view === "universe" && (
          <UniverseDossier key={route.slug} slug={route.slug} onStarted={(id) => navigate({ view: "game", id })} />
        )}
        {route.view === "game" && <GameScreen key={route.id} id={route.id} />}
      </main>
    </div>
  );
}
