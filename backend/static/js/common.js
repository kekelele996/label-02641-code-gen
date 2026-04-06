/* ===== HTML 转义 ===== */
function esc(s) {
    var d = document.createElement('div');
    d.appendChild(document.createTextNode(s));
    return d.innerHTML;
}

/* ===== Toast (顶部居中) ===== */
function toast(msg, type) {
    type = type || 'success';
    var el = document.createElement('div');
    el.className = 'toast toast-' + type;
    var icon = type === 'success'
        ? '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>'
        : '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';
    el.innerHTML = '<span class="toast-icon">' + icon + '</span><span>' + esc(msg) + '</span>';
    document.body.appendChild(el);
    requestAnimationFrame(function(){ requestAnimationFrame(function(){ el.classList.add('show'); }); });
    setTimeout(function(){ el.classList.remove('show'); setTimeout(function(){ el.remove(); }, 300); }, 2800);
}

/* ===== Confirm Dialog (自定义确认弹窗) ===== */
function showConfirm(message, onConfirm) {
    // 移除已有的确认弹窗
    var old = document.getElementById('confirmOverlay');
    if (old) old.remove();

    var overlay = document.createElement('div');
    overlay.id = 'confirmOverlay';
    overlay.className = 'confirm-overlay';
    overlay.innerHTML =
        '<div class="confirm-dialog">' +
            '<div class="confirm-icon">' +
                '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
                    '<circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>' +
                '</svg>' +
            '</div>' +
            '<div class="confirm-message">' + message + '</div>' +
            '<div class="confirm-actions">' +
                '<button class="btn btn-secondary confirm-cancel">取消</button>' +
                '<button class="btn btn-danger confirm-ok">确认删除</button>' +
            '</div>' +
        '</div>';

    document.body.appendChild(overlay);

    // 动画入场
    requestAnimationFrame(function(){ overlay.classList.add('show'); });

    var cancelBtn = overlay.querySelector('.confirm-cancel');
    var okBtn = overlay.querySelector('.confirm-ok');

    function close() {
        overlay.classList.remove('show');
        setTimeout(function(){ overlay.remove(); }, 200);
    }

    cancelBtn.onclick = close;
    okBtn.onclick = function() { close(); onConfirm(); };
    overlay.onclick = function(e) { if (e.target === overlay) close(); };

    // ESC 关闭
    function onKey(e) { if (e.key === 'Escape') { close(); document.removeEventListener('keydown', onKey); } }
    document.addEventListener('keydown', onKey);
}

/* ===== Formatters ===== */
function formatSize(bytes) {
    if (!bytes) return '—';
    var u = ['B','KB','MB','GB','TB'];
    var i = 0;
    while (bytes >= 1024 && i < u.length - 1) { bytes /= 1024; i++; }
    return bytes.toFixed(i > 0 ? 1 : 0) + ' ' + u[i];
}

function pad(n){ return String(n).padStart(2,'0'); }

function formatTime(ts) {
    if (!ts) return '—';
    var d = new Date(ts * 1000);
    var now = new Date();
    var diff = (now - d) / 1000;
    if (diff < 60) return '刚刚';
    if (diff < 3600) return Math.floor(diff/60) + ' 分钟前';
    if (diff < 86400 && d.getDate() === now.getDate()) return '今天 ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
    return d.getFullYear() + '-' + pad(d.getMonth()+1) + '-' + pad(d.getDate()) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
}

/* ===== File Icons ===== */
function fileIconInfo(name, isDir) {
    if (isDir) return {icon:'📁', cls:'dir'};
    var ext = name.split('.').pop().toLowerCase();
    var map = {
        pdf:{icon:'📕',cls:'doc'},doc:{icon:'📘',cls:'doc'},docx:{icon:'📘',cls:'doc'},
        xls:{icon:'📗',cls:'doc'},xlsx:{icon:'📗',cls:'doc'},ppt:{icon:'📙',cls:'doc'},pptx:{icon:'📙',cls:'doc'},
        jpg:{icon:'🖼️',cls:'img'},jpeg:{icon:'🖼️',cls:'img'},png:{icon:'🖼️',cls:'img'},gif:{icon:'🖼️',cls:'img'},svg:{icon:'🖼️',cls:'img'},webp:{icon:'🖼️',cls:'img'},
        mp4:{icon:'🎬',cls:'media'},avi:{icon:'🎬',cls:'media'},mov:{icon:'🎬',cls:'media'},mp3:{icon:'🎵',cls:'media'},wav:{icon:'🎵',cls:'media'},
        zip:{icon:'📦',cls:'archive'},rar:{icon:'📦',cls:'archive'},'7z':{icon:'📦',cls:'archive'},tar:{icon:'📦',cls:'archive'},gz:{icon:'📦',cls:'archive'}
    };
    return map[ext] || {icon:'📄', cls:'file'};
}

var chevronSvg = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>';

/* ===== Logout ===== */
async function logout() {
    await fetch('/api/logout', {method:'POST'});
    window.location.href = '/login';
}
