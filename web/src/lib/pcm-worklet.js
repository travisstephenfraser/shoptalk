// AudioWorkletProcessor: forwards each 128-frame mono block (channels averaged) to the main thread
// as a Float32Array at the context's sample rate. Original to this repo; see web/NOTICE.md.
class PcmCapture extends AudioWorkletProcessor {
  process(inputs) {
    const input = inputs[0];
    if (!input || input.length === 0) return true;
    const frames = input[0].length;
    const mono = new Float32Array(frames);
    for (const channel of input) for (let i = 0; i < frames; i++) mono[i] += channel[i] / input.length;
    this.port.postMessage(mono, [mono.buffer]);
    return true;
  }
}

registerProcessor("pcm-capture", PcmCapture);
