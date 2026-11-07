var tableSale;
var sede = localStorage.getItem('sede');
var sede_id = 0;

function details_vents(d) {
  let html = '';
  html += `<span><b>Cliente:</b></span><br>`;
  html += `<span> ${escapeHtml(d.client.names)} ${escapeHtml(d.client.identity)}${escapeHtml(d.client.ci)} ${escapeHtml(d.client.contact)}</span><hr>`;
  html += `<span><b>Nº Factura:</b></span><br>`;
  html += `<span>${escapeHtml(d.invoice_number)}</span><br>`;
  if (d.has_cashea && !d.cashea_percent) {
    html += `<span><b>Pago con Cashea</b></span><br>`;
  }
  if (d.cashea_percent) {
    html += `<span><b>Venta con Cashea:</b></span><br>`;
    html += `<span>Los precios incluyen un recargo del ${d.cashea_percent} %</span><br>`;
  }
  if (d.budget_number) {
    html += `<span><b>Presupuesto Nº:</b></span><br>`;
    html += `<span>${escapeHtml(d.budget_number)}</span><br>`;
  }
  html += `<span><b>Estado:</b></span><br>`;
  if (d.status == 0)
    html += `<span class="badge badge-success text-dark pointer-1">Pagada</span><hr>`;
  else if (d.status == 1)
    html += `<span class="badge badge-warning text-dark pointer-1">Crédito</span><hr>`;
  else if (d.status == 2)
    html += `<span class="badge badge-warning text-dark pointer-1">Anulada</span><br>`;
  if (d.status == 2 && d.cancel_reason) {
    let esc = (v) => $('<div>').text(v || '').html();
    html += `<span>Anulada por ${esc(d.cancelled_by)} el ${esc(d.cancelled_at)}: ${esc(d.cancel_reason)}</span><hr>`;
  } else if (d.status == 2) {
    html += `<hr>`;
  }
  if (d.includes_workshop) {
    html += '<span><b>Servicio de taller:</b></span><br>';
    if (d.vehicle) {
      html += `<span>Vehículo: ${escapeHtml(d.vehicle.plate)} - ${escapeHtml(d.vehicle.brand)} ${escapeHtml(d.vehicle.model)}</span><br>`;
    }
    let mechanics = (d.mechanics || []).map((m) => `${escapeHtml(m.names)} (${m.pay_percentage}%)`).join(', ');
    html += `<span>Mecánicos: ${mechanics || '-'}</span><hr>`;
  }
  html += '<span><b>PRODUCTOS:</b></span><hr>';
  $.each(d.det, function (key, value) {
    html += `<span> ${escapeHtml(value.prod.brand)} ${escapeHtml(value.prod.product)} (${escapeHtml(value.prod.type_product.name)})</span><br>`;
    html += `<span>Cantidad: ${value.quantity}</span><br>`;
    html += `<span>Precio: ${value.price}</span>`;
    if (d.cashea_percent) html += ` <small class="text-muted">(precio Cashea)</small>`;
    // Precio sin el recargo Cashea: es el que se compara con el precio de lista del día
    let basePrice = d.cashea_percent ? Math.round((parseFloat(value.price) * 10000) / (100 + parseFloat(d.cashea_percent))) / 100 : parseFloat(value.price);
    if (d.budget_number && value.list_price !== null && value.list_price !== undefined && parseFloat(value.list_price) !== basePrice) {
      html += ` <small class="text-muted">(precio del presupuesto)</small>`;
    }
    html += `<br>`;
    html += `<span>Subtotal: ${value.total}</span><hr>`;
  });
  html += `<span><b>Subtotal:</b></span><br>`;
  html += `<span>${d.subtotal}</span><br>`;
  html += `<span><b>Descuento:</b></span><br>`;
  html += `<span>${d.discount}<br>`;
  html += `<span><b>Total ($):</b></span><br>`;
  html += `<span>${d.total}$</span><hr>`;
  html += `<span><b>Total (Bs):</b></span><br>`;
  html += `<span>${d.totalBs}</span><br><hr>`;
  html += `<span><b>Método de Pago Nº 1:</b></span><br>`;
  html += `<span>${escapeHtml(d.method_pay.name)}</span><br>`;
  html += `<span>${d.received} ${d.method_pay.type_symbol}</span><br><hr>`;
  html += '<span><b>Método de Pago Nº 2:</b></span><br>';
  html += `<span>${escapeHtml(d.method_pay1.name)}</span><br>`;
  html += `<span>${d.received1} ${d.method_pay1.type_symbol}</span><br><hr>`;
  html += '<span><b>Método de Pago Nº 3:</b></span><br>';
  html += `<span>${escapeHtml(d.method_pay2.name)}</span><br>`;
  html += `<span>${d.received2} ${d.method_pay2.type_symbol}</span><br><hr>`;
  html += '<span><b>Notas y/o Descripción:</b></span><br>';
  html += `<span>${escapeHtml(d.description)}</span>`;

  document.getElementById('detailsVent').innerHTML = html;
  $('#modalDetails').show();
}

function getData(start, end) {
  tableSale = $('#data').DataTable({
    ordering: true,
    order: [[2, 'desc']],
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
      data: {
        sede: sede,
        action: 'searchdata',
        start: start,
        end: end,
        workshop: $('#filter-workshop').val(),
        sale_type: $('#filter-type').val(),
      },
      dataSrc: '',
    },
    columns: [
      { data: 'user', render: $.fn.dataTable.render.text() },
      { data: 'datehour' },
      { data: 'invoice_number' },
      { data: 'type_sale' },
      { data: 'status' },
      { data: 'client' },
      { data: 'total' },
      { data: 'id' },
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
        targets: [-6, -7],
        orderable: true,
        class: 'text-center',
      },
      {
        targets: [-6],
        render: function (data, type, row) {
          if (type !== 'display') return data;
          let badge = row.includes_workshop
            ? ' <span class="badge badge-info" title="Incluye servicio de taller"><i class="fas fa-wrench"></i> Taller</span>'
            : '';
          return escapeHtml(data) + badge;
        },
      },
      {
        targets: [-5],
        orderable: true,
        render: function (data, type, row) {
          let typeSale = '';
          if (data == 'Al Contado') typeSale = 'Contado';
          else typeSale = 'Crédito';
          return typeSale;
        },
      },
      {
        targets: [-4],
        orderable: true,
        render: function (data, type, row) {
          let status = '';
          if (data == 0)
            status = `<span class="badge badge-success text-white pointer-1" style="width: 60px;">Pagada</span>`;
          else if (data == 1)
            status = `<span class="badge badge-warning text-dark pointer-1" style="width: 60px;">Crédito</span>`;
          else if (data == 2)
            status = `<span class="badge badge-secondary text-white pointer-1" style="width: 60px;">Anulada</span>`;
          return status;
        },
      },
      {
        targets: [-3],
        render: function (data, type, row) {
          let client = `<i>${escapeHtml(data.names)} (${escapeHtml(data.ci)}) ${escapeHtml(data.contact)}</i>`;
          return client;
        },
      },
      {
        targets: [-2],
        orderable: true,
        class: 'text-center',
        render: function (data, type, row) {
          if (row.status == 2)
            return `<span class="badge badge-secondary text-white pointer-1" style="width: 80px;">${data}</span>`;
          else
            return `<span class="badge badge-success text-white pointer-1" style="width: 80px;">${data}</span>`;
        },
      },
      {
        targets: [-1],
        class: 'text-center',
        orderable: false,
        render: function (data, type, row) {
          let buttons =
            '<a data-title="Detalles" rel="details" class="btn btn-success btn-smp btn-flat"><i class="fas text-dark fa-search"></i></a> ';
          buttons +=
            '<a data-title="Nota de Entrega" rel="pdfInvoice" class="btn btn-info btn-smp btn-flat"><i class="fas text-dark fa-file-alt"></i></a> ';
          buttons +=
            '<a data-title="Anular" href="#" rel="return" type="button" class="btn btn-danger btn-smp btn-flat"><i class="fas text-dark fa-undo"></i></a> ';
          return buttons;
        },
      },
    ],
    initComplete: function (settings, json) {},
  });
}

$(function () {
  function period() {
    return `start=${$('input[name="input-date"]').val()}&end=${$('input[name="input-date-2"]').val()}`;
  }

  // Reporte de ventas por período, según el filtro de taller del listado
  $('.btn-report-sales').on('click', function (e) {
    e.preventDefault();
    window.open(`/panel/reportes/ventas/pdf/?${period()}&workshop=${$('#filter-workshop').val()}&sale_type=${$('#filter-type').val()}`, '_blank');
  });

  // Cierre de caja (reporte por método de pago, como antes)
  $('.btn-report-cash').on('click', function (e) {
    e.preventDefault();
    let start = $('input[name="input-date"]').val();
    let end = $('input[name="input-date-2"]').val();
    window.open(`/panel/ventas/reporte/pdf/1/${start}/${end}/`);
  });

  $('.btn-report-mechanics').on('click', function (e) {
    e.preventDefault();
    $('#mechanicPayPeriod').text(`${$('input[name="input-date"]').val()} al ${$('input[name="input-date-2"]').val()}`);
    $('#modalMechanicPay').modal('show');
  });

  $('#btnGenerateMechanicPay').on('click', function () {
    window.open(`/panel/reportes/mecanicos/pdf/?${period()}&employee=${$('#mechanicPayEmployee').val()}`, '_blank');
    $('#modalMechanicPay').modal('hide');
  });
});

$(function () {
  $('#i_card_title').removeClass().addClass('text-dark fas fa-city');
  $('#i_card_title2').removeClass().addClass('text-dark fas fa-shopping-cart');

  $('#datejoined').datetimepicker({
    format: 'YYYY-MM-DD',
    date: moment().format('YYYY-MM-DD'),
    locale: 'es',
  });

  $('#date_end').datetimepicker({
    format: 'YYYY-MM-DD',
    date: moment().format('YYYY-MM-DD'),
    locale: 'es',
  });

  $('#input-date').datetimepicker({
    format: 'YYYY-MM-DD',
    date: moment().format('YYYY-MM-DD'),
    locale: 'es',
  });

  $('#input-date-2').datetimepicker({
    format: 'YYYY-MM-DD',
    date: moment().format('YYYY-MM-DD'),
    locale: 'es',
  });

  $('#input-date, #input-date-2, #filter-workshop, #filter-type').on('change', function () {
    let start = $('input[name="input-date"]').val();
    let end = $('input[name="input-date-2"]').val();
    getData(start, end);
  });

  let start = $('input[name="input-date"]').val();
  let end = $('input[name="input-date-2"]').val();
  getData(start, end);
});

$(function () {
  $('#data tbody')
    .on('click', 'a[rel="details"]', function () {
      let tr = tableSale.cell($(this).closest('td, li')).index();
      let data = tableSale.row(tr.row).data();
      details_vents(data);
      $('#modalDetails').modal('show');
    })
    .on('click', 'a[rel="pdfInvoice"]', function () {
      let tr = tableSale.cell($(this).closest('td, li')).index();
      let data = tableSale.row(tr.row).data();
      alertSweetSuccess('Nota de entrega con éxito');
      window.open(`/panel/ventas/factura/pdf/${data.id}/`, '_blank');
    })
    .on('click', 'a[rel="return"]', function () {
      let tr = tableSale.cell($(this).closest('td, li')).index();
      let data = tableSale.row(tr.row).data();
      let parameters = new FormData();
      parameters.append('sede', sede);
      parameters.append('action', 'return');
      parameters.append('id', data.id);
      // Una venta asociada a Cashea lleva una advertencia más clara; el diálogo es el mismo
      let isCashea = !!data.has_cashea;
      $.confirm({
        theme: 'material',
        title: isCashea ? 'Anular venta con Cashea' : 'Notificación',
        icon: 'fa fa-info',
        content: isCashea
          ? '<p><b>Está a punto de anular una venta asociada a Cashea.</b></p>' +
            '<p>Se anulará la factura y también su cuenta por cobrar a Cashea. ¿Desea continuar? Indique el motivo:</p>' +
            '<input type="text" class="form-control cancel-reason" maxlength="255" autocomplete="off">' +
            '<small class="text-danger cancel-reason-error" style="display: none;"></small>'
          : '<p>Se ANULARÁ la factura. Indique el motivo:</p>' +
            '<input type="text" class="form-control cancel-reason" maxlength="255" autocomplete="off">' +
            '<small class="text-danger cancel-reason-error" style="display: none;"></small>',
        columnClass: 'small',
        typeAnimated: true,
        buttons: {
          // "No" a la izquierda y discreto; "Sí, anular" a la derecha, resaltado en rojo
          no: {
            text: 'No',
            btnClass: 'btn-default',
            action: function () {},
          },
          yes: {
            text: 'Sí, anular',
            btnClass: 'btn-red',
            action: function () {
              let reason = this.$content.find('.cancel-reason').val().trim();
              if (!reason) {
                // El aviso va dentro del diálogo: un mensaje aparte quedaría detrás del modal
                this.$content.find('.cancel-reason-error').text('Debe indicar el motivo de la anulación').show();
                this.$content.find('.cancel-reason').addClass('is-invalid').focus();
                return false;
              }
              parameters.append('reason', reason);
              submit_with_ajax(window.location.pathname, parameters, function (response) {
                alertSweetSuccess('Factura anulada con éxito');
                setTimeout(tableSale.ajax.reload(), 5000);
              });
            },
          },
        },
      });
    });
});

$(function () {
  $('.formOfficeGuide').on('submit', function (e) {
    e.preventDefault();
    convertToUpperCase();
    // Validations in the form
    let parameters = new FormData(this);
    parameters.append('sede', sede);
    submit_with_ajax_msj(
      window.location.pathname,
      'Notificación',
      '¿Está seguro de generar la Orden de Entrega?',
      parameters,
      function (response) {
        window.open(
          '/panel/sale/invoice/pdf/' + response.sede + '/' + response.id + '/',
          '_blank'
        );
        alertSweetSuccess('Orden de Entrega generada');
        setTimeout(window.location.reload(), 5000);
      }
    );
  });

  $('.formInvoicePay').on('submit', function (e) {
    e.preventDefault();
    convertToUpperCase();
    let parameters = new FormData(this);
    parameters.append('sede', sede);
    parameters.append('action', 'addPayment');
    submit_with_ajax(window.location.pathname, parameters, function (response) {
      $('#modalPayments').modal('hide');
      alertSweetSuccess('Abono registrado con exito');
      setTimeout(tableSale.ajax.reload(), 5000);
    });
  });
});
