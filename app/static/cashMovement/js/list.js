var tbCashMovement;
var sede = localStorage.getItem('sede');

function getData(start, end) {
  tbCashMovement = $('#data').DataTable({
    ordering: true,
    order: [],
    searching: true,
    paging: true,
    info: false,
    pageLength: 20,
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
      },
      dataSrc: '',
    },
    columns: [
      { data: 'date_time', render: $.fn.dataTable.render.text() },
      { data: 'tipo' },
      { data: 'method_pay' },
      { data: 'amount_dl' },
      { data: 'amount_bs' },
      { data: 'description', render: $.fn.dataTable.render.text() },
      { data: 'status' },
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
        targets: [1],
        class: 'text-center',
        render: function (data) {
          let css = data === 'INGRESO' ? 'badge-success' : 'badge-danger';
          return `<span class="badge ${css}">${escapeHtml(data)}</span>`;
        },
      },
      {
        targets: [2],
        render: function (data) {
          return escapeHtml(data.name);
        },
      },
      {
        targets: [3, 4],
        class: 'text-right',
        render: $.fn.dataTable.render.number('.', ',', 2),
      },
      {
        targets: [6],
        class: 'text-center',
        render: function (data) {
          return data == 1
            ? '<span class="badge badge-success">Registrado</span>'
            : '<span class="badge badge-warning">Anulado</span>';
        },
      },
      {
        targets: [7],
        class: 'text-center',
        orderable: false,
        render: function (data, type, row) {
          if (!window.IS_SUPERUSER || row.status != 1) return '';
          return '<a href="#" rel="delete" data-title="Anular" class="btn btn-danger btn-smp btn-flat"><i class="fas text-dark fa-trash-alt"></i></a>';
        },
      },
    ],
  });
}

$(function () {
  $('#i_card_title').removeClass().addClass('text-dark fas fa-calculator');

  $('#input-date').datetimepicker({ format: 'YYYY-MM-DD', date: moment().format('YYYY-MM-DD'), locale: 'es' });
  $('#input-date-2').datetimepicker({ format: 'YYYY-MM-DD', date: moment().format('YYYY-MM-DD'), locale: 'es' });

  function refresh() {
    getData($('input[name="input-date"]').val(), $('input[name="input-date-2"]').val());
  }

  $('#input-date, #input-date-2').on('change', refresh);
  refresh();

  $('#data tbody').on('click', 'a[rel="delete"]', function (e) {
    e.preventDefault();
    let tr = tbCashMovement.cell($(this).closest('td, li')).index();
    let data = tbCashMovement.row(tr.row).data();
    let parameters = new FormData();
    parameters.append('sede', sede);
    parameters.append('action', 'delete');
    parameters.append('id', data.id);
    submit_with_ajax_msj(
      window.location.pathname,
      'Notificación',
      'Se ANULARÁ este movimiento de caja y dejará de contarse en los reportes. ¿Desea continuar?',
      parameters,
      function () {
        alertSweetSuccess('Movimiento anulado con éxito');
        tbCashMovement.ajax.reload();
      }
    );
  });
});
