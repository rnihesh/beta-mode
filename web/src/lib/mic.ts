export type Mic = { stop: () => void };

/** Streams the microphone as 16 kHz PCM16. While `quiet()` is true it sends silence instead,
 *  so Beta Mode doesn't listen to its own warning. */
export async function openMic(onAudio: (pcm: ArrayBuffer, level: number) => void, quiet: () => boolean): Promise<Mic> {
  const stream = await navigator.mediaDevices.getUserMedia({
    // Noise suppression would remove the caller's voice, which comes from a loudspeaker.
    audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: true, channelCount: 1 },
  });
  const context = new AudioContext();
  const stop = () => {
    stream.getTracks().forEach((track) => track.stop());
    void context.close().catch(() => undefined);
  };
  try {
    await context.audioWorklet.addModule("/pcm-worklet.js");
    const node = new AudioWorkletNode(context, "pcm-worklet", { numberOfOutputs: 0 });
    node.port.onmessage = ({ data }: MessageEvent<{ pcm: ArrayBuffer; peak: number }>) =>
      quiet() ? onAudio(new ArrayBuffer(data.pcm.byteLength), 0) : onAudio(data.pcm, data.peak);
    context.createMediaStreamSource(stream).connect(node);
    await context.resume();
  } catch (error) {
    stop();
    throw error;
  }
  return { stop };
}
