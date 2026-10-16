import { loadLibrary } from '../content/loadPacks';
import { LibraryScreen } from './library/LibraryScreen';

// Manifests are bundled at build time, so the library is computed once at startup.
const library = loadLibrary();

export function App() {
  return <LibraryScreen packs={library.manifests} problems={library.problems} />;
}
