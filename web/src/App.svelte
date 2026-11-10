<script lang="ts">
  import AskScreen from "./ask/AskScreen.svelte";
  import { createApi } from "./lib/api";
  import { AudioRecorder } from "./lib/audio";
  import { createSession } from "./lib/session";

  // Board, Docs and the tab bar arrive in Tasks 12 and 13; their hand-offs from Ask are wired there.
  const api = createApi();
  const recorder = new AudioRecorder();
  const session = createSession();
</script>

<AskScreen {api} {recorder} {session} />
