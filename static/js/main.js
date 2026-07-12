document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.reveal').forEach((element, index) => {
    window.setTimeout(() => element.classList.add('show'), index * 40);
  });
});

window.ShoesMart = {
  setBadgeCount(count) {
    document.querySelectorAll('.badge-dot').forEach((badge) => {
      badge.textContent = String(count);
    });
  },
  showOverlay(overlayId) {
    const overlay = document.getElementById(overlayId);
    if (overlay) {
      overlay.classList.add('show');
    }
  },
  hideOverlay(overlayId) {
    const overlay = document.getElementById(overlayId);
    if (overlay) {
      overlay.classList.remove('show');
    }
  },
};
