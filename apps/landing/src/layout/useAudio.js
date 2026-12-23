import { onBeforeUnmount, ref } from 'vue';

// 以媒体元素的事件为准，播放被中断时不显示加载错误。
export function useAudio() {
  const player = ref();
  const playing = ref(false);
  const failed = ref(false);

  function pause() {
    player.value.pause();
    playing.value = false;
  }

  function onError() {
    playing.value = false;
    failed.value = true;
  }

  async function toggle() {
    const audio = player.value;
    if (!audio.paused) {
      pause();
      return;
    }
    if (failed.value) audio.load();
    failed.value = false;
    try {
      await audio.play();
    } catch (error) {
      if (error.name !== 'AbortError') onError();
    }
  }

  onBeforeUnmount(pause);
  return { player, playing, failed, toggle, pause, onError };
}
