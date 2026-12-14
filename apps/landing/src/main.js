import { h, render } from 'vue';

import { KunButton } from '@kungal/ui-vue';

const start = document.querySelector('#start-action');
const startLink = start?.querySelector('a');

if (start && startLink) {
  const href = startLink.getAttribute('href');
  const label = startLink.textContent;
  render(
    h(KunButton, { href, className: 'button primary' }, () => label),
    start,
  );
  startLink.remove();
}

const copy = document.querySelector('#copy-action');
const commands = document.querySelector('#commands');
const status = document.querySelector('#copy-status');

if (copy && commands && status && navigator.clipboard?.writeText) {
  const onClick = async () => {
    status.textContent = '';
    try {
      await navigator.clipboard.writeText(commands.textContent.trim());
      status.textContent = '命令已复制。';
    } catch {
      status.textContent = '无法复制，请手动选中命令。';
    }
  };
  render(
    h(KunButton, { id: 'copy', size: 'sm', variant: 'bordered', onClick }, () => '复制命令'),
    copy,
  );
}
