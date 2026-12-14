'use strict';
document.querySelector('#open').onclick = async () => {
  await chrome.tabs.create({ url: chrome.runtime.getURL('dashboard.html') });
  window.close();
};
