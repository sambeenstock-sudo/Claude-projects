import { useEffect, useState } from 'react';
import type { Character } from '../engine/character/character';
import type { Pack } from '../engine/pack/schema';
import { startGame } from '../engine/scene/runner';
import type { GameState } from '../engine/scene/state';
import { loadLibrary } from '../content/loadPacks';
import { CharacterCreation } from './create/CharacterCreation';
import { GameScreen } from './game/GameScreen';
import { LibraryScreen } from './library/LibraryScreen';

// Manifests are bundled at build time, so the library is computed once at startup.
const library = loadLibrary();

type Screen =
  | { name: 'library' }
  | { name: 'create'; pack: Pack }
  | { name: 'play'; pack: Pack; state: GameState };

export function App() {
  const [screen, setScreen] = useState<Screen>({ name: 'library' });
  const toLibrary = () => setScreen({ name: 'library' });

  useEffect(() => window.scrollTo?.(0, 0), [screen.name]);

  if (screen.name === 'create') {
    const { pack } = screen;
    const begin = (character: Character) =>
      // The clock only seeds the run; everything after is reproducible from the seed.
      setScreen({ name: 'play', pack, state: startGame(pack, character, Date.now() >>> 0) });
    return <CharacterCreation pack={pack} onCancel={toLibrary} onCreate={begin} />;
  }

  if (screen.name === 'play') {
    const { pack } = screen;
    return (
      <GameScreen
        pack={pack}
        state={screen.state}
        onChange={(state) => setScreen({ name: 'play', pack, state })}
        onNewCharacter={() => setScreen({ name: 'create', pack })}
        onLibrary={toLibrary}
      />
    );
  }

  return (
    <LibraryScreen
      packs={library.manifests}
      problems={library.problems}
      onBegin={(pack) => setScreen({ name: 'create', pack })}
    />
  );
}
