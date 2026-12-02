/**
 * Consola HMI · demostración interactiva
 * Sin dependencias. Los valores son simulados en el navegador.
 */
(function () {
  'use strict';

  var root = document.querySelector('[data-hmi]');
  if (!root) return;

  var reduced = window.matchMedia('(prefers-reduced-motion: reduce)');

  var POINTS = {
    energia: {
      titulo: 'Subestación y transformadores',
      grupo: 'Energía',
      tone: '#ffc93c',
      estado: 'Operación normal',
      nota: 'Mandos disponibles: corte por circuito y cambio de punto de consigna. Exigen rol Eléctrico, interbloqueo con la planta y doble confirmación.',
      datos: [['Consumo', '182,4 kW'], ['Factor de potencia', '0,91'], ['Carga del tablero', '64 %'], ['Última lectura', 'hace 2 s']]
    },
    acceso: {
      titulo: 'Acceso vehicular y caseta',
      grupo: 'Acceso',
      tone: '#57f2c1',
      estado: 'Un carril operando',
      nota: 'Cada apertura queda asociada a una credencial y a un vehículo. Las barreras se liberan con rol Portería o con apertura remota registrada.',
      datos: [['Ingresos hoy', '146'], ['Vehículos dentro', '23'], ['Barreras', '2 de 3'], ['Última apertura', 'hace 1 min']]
    },
    cctv: {
      titulo: 'Red de cámaras y control de acceso',
      grupo: 'CCTV',
      tone: '#36e2f2',
      estado: '112 de 128 en línea',
      nota: 'La consola abre el canal en vivo, exporta el segmento y vincula el evento con la bitácora. La descarga queda registrada con usuario y motivo.',
      datos: [['Cámaras', '128'], ['En línea', '112 · 87 %'], ['Degradadas', '9'], ['Grabación', '30 días']]
    },
    red: {
      titulo: 'Módulo técnico y red de datos',
      grupo: 'Red y datos',
      tone: '#8bf3fb',
      estado: 'Gateway sincronizado',
      nota: 'El gateway local sostiene la operación sin nube y sincroniza al reconectar. La latencia y la disponibilidad se miden por enlace, no por promedio.',
      datos: [['Nodos activos', '4.580'], ['Latencia media', '12 ms'], ['Disponibilidad 30 d', '99,98 %'], ['Cola local', '0 eventos']]
    },
    alerta: {
      titulo: 'Alarma activa · cubierta de bodega',
      grupo: 'CCTV',
      tone: '#ff3d9a',
      estado: 'Pérdida de video · CAM 04A',
      nota: 'Alarma de severidad alta: se reconoce, se abre el canal vecino y se genera la orden de mantenimiento. Todo el recorrido queda en la bitácora.',
      datos: [['Origen', 'CAM 04A'], ['Severidad', 'Alta'], ['Inicio', '00:21'], ['Responsable', 'Turno 1']]
    }
  };

  /* ---------------- reloj ---------------- */
  var clock = root.querySelector('[data-hmi-clock]');
  function paintClock() {
    if (!clock) return;
    var now = new Date();
    var parts = [now.getHours(), now.getMinutes(), now.getSeconds()].map(function (n) {
      return n < 10 ? '0' + n : String(n);
    });
    clock.textContent = parts.join(':');
  }
  paintClock();
  setInterval(paintClock, 1000);

  /* ---------------- detalle del punto ---------------- */
  var detail = root.querySelector('[data-hmi-detail]');
  var pins = Array.prototype.slice.call(root.querySelectorAll('[data-point]'));

  function paintDetail(key) {
    var p = POINTS[key];
    if (!p || !detail) return;
    var filas = p.datos.map(function (d) {
      return '<div><dt>' + d[0] + '</dt><dd>' + d[1] + '</dd></div>';
    }).join('');
    detail.style.setProperty('--tone', p.tone);
    detail.innerHTML =
      '<h5>Punto seleccionado</h5>' +
      '<div class="hmi-d-top"><strong>' + p.titulo + '</strong><span>' + p.grupo + '</span><span>' + p.estado + '</span></div>' +
      '<dl>' + filas + '</dl>' +
      '<p class="hmi-d-note">' + p.nota + '</p>';
  }

  pins.forEach(function (pin) {
    pin.addEventListener('click', function () {
      pins.forEach(function (other) { other.classList.remove('is-on'); });
      pin.classList.add('is-on');
      paintDetail(pin.getAttribute('data-point'));
    });
  });
  paintDetail('alerta');

  /* ---------------- capas ---------------- */
  Array.prototype.forEach.call(root.querySelectorAll('input[data-layer]'), function (input) {
    input.addEventListener('change', function () {
      var group = input.getAttribute('data-layer');
      var visible = input.checked;
      Array.prototype.forEach.call(root.querySelectorAll('[data-group="' + group + '"]'), function (el) {
        el.hidden = !visible;
      });
    });
  });

  /* ---------------- alarmas ---------------- */
  var alarmKpi = root.querySelector('[data-hmi-kpi="alarmas"]');
  Array.prototype.forEach.call(root.querySelectorAll('[data-hmi-ack]'), function (btn) {
    btn.addEventListener('click', function () {
      var item = btn.closest('.hmi-alarm');
      if (!item || item.classList.contains('is-done')) return;
      item.classList.add('is-done');
      btn.textContent = 'OK';
      btn.disabled = true;
      var pending = root.querySelectorAll('.hmi-alarm:not(.is-done)').length;
      if (alarmKpi) alarmKpi.textContent = pending < 10 ? '0' + pending : String(pending);
    });
  });

  /* ---------------- zoom del escenario ---------------- */
  var stage = root.querySelector('[data-hmi-stage]');
  var zoom = 1;
  function paintZoom() {
    if (stage) stage.style.setProperty('--hmi-zoom', zoom.toFixed(2));
  }
  Array.prototype.forEach.call(root.querySelectorAll('[data-hmi-zoom]'), function (btn) {
    btn.addEventListener('click', function () {
      zoom = btn.getAttribute('data-hmi-zoom') === 'in' ? Math.min(1.5, zoom + 0.15) : Math.max(1, zoom - 0.15);
      paintZoom();
    });
  });

  /* ---------------- series simuladas ---------------- */
  function setKpi(name, value) {
    Array.prototype.forEach.call(root.querySelectorAll('[data-hmi-kpi="' + name + '"]'), function (el) {
      el.textContent = value;
    });
  }

  function fmt(value, decimals) {
    return value.toFixed(decimals).replace('.', ',');
  }

  var demand = [];
  for (var i = 0; i < 48; i++) {
    var base = 120 + 55 * Math.sin((i / 48) * Math.PI * 1.15) + Math.random() * 12;
    demand.push(base);
  }

  var sparkLine = root.querySelector('[data-hmi-spark]');
  var sparkFill = root.querySelector('[data-hmi-spark-fill]');

  function paintSpark() {
    if (!sparkLine) return;
    var w = 240, h = 80, pad = 4;
    var min = Math.min.apply(null, demand);
    var max = Math.max.apply(null, demand);
    var span = max - min || 1;
    var pts = demand.map(function (v, idx) {
      var x = pad + (idx / (demand.length - 1)) * (w - pad * 2);
      var y = h - pad - ((v - min) / span) * (h - pad * 2);
      return [x.toFixed(1), y.toFixed(1)];
    });
    var line = pts.map(function (p, idx) { return (idx ? 'L' : 'M') + p[0] + ' ' + p[1]; }).join(' ');
    sparkLine.setAttribute('d', line);
    if (sparkFill) {
      sparkFill.setAttribute('d', line + ' L' + (w - pad) + ' ' + h + ' L' + pad + ' ' + h + ' Z');
    }
  }
  paintSpark();

  var donut = root.querySelector('[data-hmi-donut]');
  var donutVal = root.querySelector('[data-hmi-donut-val]');
  var circumference = 2 * Math.PI * 48;

  function paintDonut(pct) {
    if (donut) donut.setAttribute('stroke-dashoffset', String(circumference * (1 - pct / 100)));
    if (donutVal) donutVal.textContent = String(Math.round(pct));
  }
  paintDonut(72);

  var bars = Array.prototype.slice.call(root.querySelectorAll('[data-hmi-bars] rect'));
  function paintBars() {
    bars.forEach(function (rect, idx) {
      var value = 18 + Math.random() * 62;
      var height = Math.round(value);
      rect.setAttribute('height', String(height));
      rect.setAttribute('y', String(90 - height));
      if (idx % 2) rect.style.opacity = String(0.55 + Math.random() * 0.35);
    });
  }

  /* ---------------- latido de la consola ---------------- */
  if (!reduced.matches) {
    setInterval(function () {
      var equipos = 640 + Math.round(Math.random() * 4 - 2);
      var online = equipos - (33 + Math.round(Math.random() * 4 - 2)) - (10 + Math.round(Math.random() * 3 - 1));
      setKpi('equipos', String(equipos));
      setKpi('equipos2', String(equipos));
      setKpi('online', String(online));
      setKpi('online-pct', String(Math.round((online / equipos) * 100)) + ' %');
      setKpi('consumo', fmt(176 + Math.random() * 14, 1));
      setKpi('red', fmt(99.96 + Math.random() * 0.03, 2));

      demand.shift();
      demand.push(120 + 55 * Math.sin((Date.now() / 60000) % Math.PI) + Math.random() * 18);
      paintSpark();
      paintDonut(66 + Math.random() * 10);
      if (Math.random() > 0.6) paintBars();
    }, 2600);
  }

  paintBars();
})();
