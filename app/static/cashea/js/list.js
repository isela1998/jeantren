var tbCashea;
var tbHistorial;

function viewInvoice(id) {
  window.open(`/panel/ventas/factura/pdf/${id}/`, '_blank');
}

function getData(start, end) {
  let estatus = $('#filtroEstatus').val();
  tbCashea = $('#data').DataTable({
    ordering: true,
    order: [[0, 'desc']],
    searching: true,
    paging: true,
    info: false,
    pagingType: 'simple_numbers',
    responsive: true,
    autoWidth: false,
    destroy: true,
    deferRender: true,
    ajax: {
      url: window.location.pathname,
      type: 'POST',
      data: { action: 'searchdata', estatus: estatus, start: start, end: end },
      dataSrc: '',
    },
    columns: [
      { data: 'fecha_venta' },
      { data: 'venta' },
      { data: 'venta' },
      { data: 'id_transaccion_cashea' },
      { data: 'monto_financiado' },
      { data: 'estatus' },
      { data: 'conciliacion' },
    ],
    dom: '<"myCustomClass"f>rt<"bottom"lp><"clear">',
    fnDrawCallback: function () {
      $("input[type='search']").attr('id', 'searchBox');
      $("input[type='search']").attr('autocomplete', 'off');
      $("select[name='data_length'], #searchBox").removeClass('input-sm');
      $('#searchBox').css('width', '350px').focus();
      $('#data').removeClass('dataTables_filter');
    },
    columnDefs: [
      {
        targets: [-6],
        class: 'text-center',
        render: function (venta) {
          return `<span class="badge badge-info text-white pointer-2" onclick="viewInvoice(${venta.id})">${escapeHtml(venta.invoice_number)}</span>`;
        },
      },
      {
        targets: [-5],
        render: function (venta) {
          return escapeHtml(venta.client.names) + ' ' + escapeHtml(venta.client.identity) + '-' + escapeHtml(venta.client.ci);
        },
      },
      {
        targets: [-3],
        class: 'text-center',
        render: $.fn.dataTable.render.number('.', ',', 2, '$'),
      },
      {
        targets: [-2],
        class: 'text-center',
        render: function (data) {
          if (data == 'pendiente') return '<span class="badge badge-warning">Pendiente</span>';
          if (data == 'conciliado') return '<span class="badge badge-success">Conciliado</span>';
          return '<span class="badge badge-secondary">Anulado</span>';
        },
      },
      {
        targets: [-1],
        class: 'text-center',
        render: function (data) {
          return data ? '#' + data : '-';
        },
      },
    ],
  });
}

function getResumen(start, end) {
  $.ajax({
    url: window.location.pathname,
    type: 'POST',
    data: { action: 'resumen', start: start, end: end },
  }).done(function (data) {
    if (!data || data.error) return;
    $('#resumenTotalPendiente').text(parseFloat(data.total_pendiente).toFixed(2));
    $('#resumenCantidadPendiente').text(data.cantidad_pendiente);
    $('#resumenTotalConciliado').text(parseFloat(data.total_conciliado_periodo).toFixed(2));
  });
}

function recalcularConciliacion() {
  let total = 0;
  $('#dataConciliar tbody .chk-cuenta:checked').each(function () {
    total += parseFloat($(this).data('monto')) || 0;
  });
  $('#totalSeleccionado').val(total.toFixed(2));

  let recibido = parseFloat($('#monto_recibido').val()) || 0;
  let recibidoUsd = recibido;
  if ($('#moneda').val() == 'Bs') {
    let tasa = parseFloat($('#tasa_cambio').val()) || 0;
    recibidoUsd = tasa > 0 ? recibido / tasa : 0;
  }
  let comision = total - recibidoUsd;
  let porcentaje = total > 0 ? (comision / total) * 100 : 0;
  $('#comisionCalculada').val(comision.toFixed(2) + ' (' + porcentaje.toFixed(2) + '%)');
}

function openConciliarModal() {
  $('#formConciliar')[0].reset();
  $('input[name="confirm_exceso"]').val('0');
  // Por defecto se recibe en bolívares, con la tasa vigente del sistema (editable)
  $('#moneda').val('Bs');
  $('#groupTasa').show();
  $('#tasa_cambio').val(window.DOLLAR_RATE ? parseFloat(window.DOLLAR_RATE).toFixed(2) : '');

  $.ajax({
    url: window.location.pathname,
    type: 'POST',
    data: { action: 'pendientesconciliar' },
    dataType: 'json',
  }).done(function (data) {
    if (data && data.error) {
      alertSweetErrorProducts(data.error);
      return;
    }
    let tbody = $('#dataConciliar tbody');
    tbody.empty();
    (data || []).forEach(function (row) {
      tbody.append(
        '<tr>' +
          '<td><input type="checkbox" class="chk-cuenta" checked data-id="' + row.id + '" data-monto="' + row.monto_financiado + '"></td>' +
          '<td>' + escapeHtml(row.fecha_venta) + '</td>' +
          '<td>' + escapeHtml(row.venta.invoice_number) + '</td>' +
          '<td>' + escapeHtml(row.venta.client.names) + '</td>' +
          '<td>' + escapeHtml(row.id_transaccion_cashea) + '</td>' +
          '<td>' + row.monto_financiado + '</td>' +
        '</tr>'
      );
    });
    $('#checkAllCuentas').prop('checked', true);
    recalcularConciliacion();
    $('#modalConciliar').modal('show');
  });
}

function getHistorial() {
  tbHistorial = $('#dataHistorial').DataTable({
    ordering: true,
    order: [[0, 'desc']],
    searching: true,
    paging: true,
    info: false,
    pagingType: 'simple_numbers',
    responsive: true,
    autoWidth: false,
    destroy: true,
    deferRender: true,
    ajax: {
      url: window.location.pathname,
      type: 'POST',
      data: { action: 'searchconciliaciones' },
      dataSrc: '',
    },
    columns: [
      { data: 'id' },
      { data: 'fecha_deposito' },
      { data: 'cantidad_cuentas' },
      { data: 'monto_total_seleccionado' },
      { data: 'monto_recibido_usd' },
      { data: 'comision' },
      { data: 'estatus' },
      { data: 'id' },
    ],
    dom: '<"myCustomClass"f>rt<"bottom"lp><"clear">',
    columnDefs: [
      {
        targets: [-2],
        class: 'text-center',
        render: function (data) {
          return data == 'procesada'
            ? '<span class="badge badge-success">Procesada</span>'
            : '<span class="badge badge-secondary">Anulada</span>';
        },
      },
      {
        targets: [-1],
        class: 'text-center',
        orderable: false,
        render: function (data, type, row) {
          let buttons = '<a href="#" rel="detalle" data-title="Ver cuentas" class="btn btn-info btn-smp btn-flat"><i class="fas fa-list"></i></a> ';
          if (row.estatus == 'procesada') {
            buttons += '<a href="#" rel="anular" data-title="Anular" class="btn btn-danger btn-smp btn-flat"><i class="fas fa-undo"></i></a>';
          }
          return buttons;
        },
      },
    ],
  });
  $('#modalHistorial').modal('show');
}

$(function () {
  $('#i_card_title').removeClass().addClass('text-dark fas fa-credit-card');
  $('#i_card_title2').removeClass().addClass('text-dark fas fa-check-double');

  $('#input-date').datetimepicker({ format: 'YYYY-MM-DD', date: moment().format('YYYY-MM-DD'), locale: 'es' });
  $('#input-date-2').datetimepicker({ format: 'YYYY-MM-DD', date: moment().format('YYYY-MM-DD'), locale: 'es' });

  function refresh() {
    let start = $('input[name="input-date"]').val();
    let end = $('input[name="input-date-2"]').val();
    getData(start, end);
    getResumen(start, end);
  }

  $('#input-date, #input-date-2, #filtroEstatus').on('change', refresh);
  refresh();

  $('#checkAllCuentas').on('change', function () {
    $('#dataConciliar tbody .chk-cuenta').prop('checked', $(this).is(':checked'));
    recalcularConciliacion();
  });
  $('#dataConciliar').on('change', '.chk-cuenta', recalcularConciliacion);
  $('#monto_recibido, #tasa_cambio').on('change keyup', recalcularConciliacion);

  $('#moneda').on('change', function () {
    $('#groupTasa').toggle(this.value == 'Bs');
    recalcularConciliacion();
  });

  $('.btn-conciliar').on('click', function (e) {
    e.preventDefault();
    openConciliarModal();
  });

  $('.btn-historial').on('click', function (e) {
    e.preventDefault();
    getHistorial();
  });

  $('#dataHistorial tbody')
    .on('click', 'a[rel="detalle"]', function () {
      let tr = tbHistorial.cell($(this).closest('td, li')).index();
      let data = tbHistorial.row(tr.row).data();
      $.ajax({
        url: window.location.pathname,
        type: 'POST',
        data: { action: 'detalleconciliacion', id: data.id },
      }).done(function (cuentas) {
        if (cuentas && cuentas.error) {
          alertSweetErrorProducts(cuentas.error);
          return;
        }
        let tbody = $('#dataDetalle tbody');
        tbody.empty();
        (cuentas || []).forEach(function (c) {
          tbody.append(
            '<tr><td>' + escapeHtml(c.venta.invoice_number) +
            '</td><td>' + escapeHtml(c.venta.client.names) +
            '</td><td>' + escapeHtml(c.id_transaccion_cashea) + '</td><td>' + c.monto_financiado + '</td></tr>'
          );
        });
        $('#modalDetalleConciliacion').modal('show');
      });
    })
    .on('click', 'a[rel="anular"]', function () {
      let tr = tbHistorial.cell($(this).closest('td, li')).index();
      let data = tbHistorial.row(tr.row).data();
      let parameters = new FormData();
      parameters.append('action', 'anular');
      parameters.append('id', data.id);
      submit_with_ajax_msj(
        window.location.pathname,
        'Notificación',
        '¿Está seguro de anular esta conciliación? Las cuentas incluidas volverán a estado pendiente.',
        parameters,
        function () {
          alertSweetSuccess('Conciliación anulada');
          tbHistorial.ajax.reload();
          refresh();
        }
      );
    });

  $('#formConciliar').on('submit', function (e) {
    e.preventDefault();
    let ids = [];
    $('#dataConciliar tbody .chk-cuenta:checked').each(function () {
      ids.push($(this).data('id'));
    });
    if (ids.length == 0) {
      alertSweetErrorProducts('Debe seleccionar al menos una cuenta');
      return false;
    }

    let totalSel = parseFloat($('#totalSeleccionado').val()) || 0;
    let recibido = parseFloat($('#monto_recibido').val()) || 0;
    if (recibido <= 0) {
      alertSweetErrorProducts('El monto recibido debe ser mayor a 0');
      return false;
    }
    let recibidoUsd = recibido;
    if ($('#moneda').val() == 'Bs') {
      let tasa = parseFloat($('#tasa_cambio').val()) || 0;
      recibidoUsd = tasa > 0 ? recibido / tasa : 0;
    }

    let parameters = new FormData(this);
    ids.forEach(function (id) {
      parameters.append('cuentas', id);
    });

    let enviar = function () {
      submit_with_ajax(window.location.pathname, parameters, function () {
        $('#modalConciliar').modal('hide');
        alertSweetSuccess('Conciliación registrada');
        refresh();
      });
    };

    if (recibidoUsd > totalSel) {
      alert_action(
        'Monto mayor al seleccionado',
        'El monto recibido es mayor que el total seleccionado (comisión negativa). ¿Confirma que desea continuar?',
        function () {
          parameters.set('confirm_exceso', '1');
          enviar();
        },
        function () {}
      );
      return false;
    }

    enviar();
  });
});
