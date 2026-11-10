# Notice

The audio capture code in `src/lib/audio.ts` and `src/lib/pcm-worklet.js` (`AudioRecorder`,
`encodeWav`, `normalizeSamples`, `validateWav` and the PCM worklet) is original to this repo. It was
written from the backend's WAV rules (`app/transcribe.py`: 16 kHz mono PCM16, at most 30 s and 2 MiB)
and does not copy or derive from any other project's audio code.

`src/design/tokens.json` and `src/design/components.css` come from the ShopTalk design system. In
`components.css`, `.st-chips` scrolls horizontally and `.st-answer .st-btn` has
`min-height: var(--size-touch)`.
