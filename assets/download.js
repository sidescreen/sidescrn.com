const downloadOrigin = 'https://download.sidescrn.com';
const files = {windows: 'SideScreen-Windows-x86_64.exe', linux: 'SideScreen-Linux-x86_64.tar.gz'};
const downloads = document.querySelector('#downloads');
const buttons = downloads.querySelectorAll('button');
const status = document.querySelector('#download-status');

for (const button of buttons) {
  button.addEventListener('click', async () => {
    if (button.getAttribute('aria-disabled') === 'true') return;
    for (const item of buttons) item.setAttribute('aria-disabled', 'true');
    status.textContent = status.dataset.checking;

    try {
      const response = await fetch(downloadOrigin + '/latest.json', {
        cache: 'no-store',
        redirect: 'error',
        signal: AbortSignal.timeout(15000),
      });
      if (response.status === 404) {
        status.textContent = status.dataset.unavailable;
        return;
      }
      if (!response.ok) throw new Error('Manifest request failed');

      const release = await response.json();
      if (typeof release.version !== 'string' || !/^v(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}$/.test(release.version)) {
        throw new Error('Invalid release version');
      }
      const platform = button.dataset.download;
      const path = `releases/${release.version}/${files[platform]}`;
      if (release[platform] !== path) throw new Error('Invalid release asset');

      window.location.assign(downloadOrigin + '/' + path);
      status.textContent = '';
    } catch {
      status.textContent = status.dataset.error;
    } finally {
      for (const item of buttons) item.removeAttribute('aria-disabled');
    }
  });
}
downloads.hidden = false;
