<script lang="ts">
  import Shell from "./Shell.svelte";
  import { createApi } from "./lib/api";
  import { AudioRecorder } from "./lib/audio";
  import { createSession } from "./lib/session";

  const api = createApi();
  const recorder = new AudioRecorder();
  const session = createSession();
</script>

<Shell {api} {recorder} {session} />
