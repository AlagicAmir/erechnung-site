/* On an Android phone the header's "App laden" goes to Google Play (the link is in data-play once the Android app is public). */
(function () {
  if (!/Android/i.test(navigator.userAgent)) return;
  document.querySelectorAll('a[data-play]').forEach(function (a) {
    a.href = a.getAttribute('data-play');
    a.setAttribute('data-position', (a.getAttribute('data-position') || 'header') + '_play');
  });
})();
