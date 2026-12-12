/* Alkhidmat Disaster Management Assistant — embeddable chat widget.
 *
 * Usage: paste this snippet before </body> on an authorised page:
 *
 *   <script src="https://YOUR-SERVER-DOMAIN/widget.js" data-api="https://YOUR-SERVER-DOMAIN"></script>
 *
 * It renders a floating chat bubble that opens the assistant in an iframe.
 */
(function () {
  var script = document.currentScript;
  var API = (script && script.getAttribute('data-api')) || location.origin;
  var btnId = 'ak-dm-chat-btn', frameId = 'ak-dm-chat-frame';

  var css = document.createElement('style');
  css.textContent =
    '#' + btnId + '{position:fixed;bottom:20px;right:20px;width:62px;height:62px;' +
    'border-radius:50%;background:#F26122;color:#fff;border:3px solid #fff;cursor:pointer;' +
    'font-size:26px;box-shadow:0 6px 18px rgba(11,44,80,.35);z-index:99999;}' +
    '#' + btnId + ':hover{filter:brightness(1.07);}' +
    '#' + frameId + '{position:fixed;bottom:92px;right:20px;width:380px;height:560px;' +
    'max-width:calc(100vw - 40px);border-radius:14px;overflow:hidden;border:1px solid #DDE6EF;' +
    'box-shadow:0 10px 34px rgba(11,44,80,.28);z-index:99999;display:none;background:#fff;}' +
    '@media(max-width:480px){#' + frameId + '{right:10px;bottom:84px;width:calc(100vw - 20px);height:calc(100vh - 120px);}}';
  document.head.appendChild(css);

  var btn = document.createElement('button');
  btn.id = btnId;
  btn.setAttribute('aria-label', 'Chat with Alkhidmat Disaster Management Assistant');
  btn.textContent = '\uD83C\uDFD8\uFE0F'; // 🏠 shelter
  document.body.appendChild(btn);

  var frame = document.createElement('iframe');
  frame.id = frameId;
  frame.src = API + '/';
  frame.setAttribute('allow', 'clipboard-write');
  frame.setAttribute('title', 'Alkhidmat Disaster Management Assistant');
  document.body.appendChild(frame);

  btn.addEventListener('click', function () {
    var open = frame.style.display === 'block';
    frame.style.display = open ? 'none' : 'block';
    if (!open) frame.src = API + '/';
  });
})();
