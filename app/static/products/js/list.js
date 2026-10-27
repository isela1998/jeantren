var tbProduct;
var modal_title;
var sede = localStorage.getItem('sede');
var sede_id = 0;

function getData() {
  $('#i_card_title').removeClass().addClass('text-dark fas fa-boxes');
  $('#i_card_title2').removeClass().addClass('text-dark fas fa-th-list');

  tbProduct = $('#data').DataTable({
    ordering: true,
    searching: true,
    pageLength: 10,
    paging: true,
    info: false,
    pagingType: 'simple_numbers',
    responsive: false,
    autoWidth: false,
    destroy: true,
    deferRender: true,
    ajax: {
      url: window.location.pathname,
      type: 'POST',
      data: {
        sede: sede,
        action: 'searchdata',
      },
      dataSrc: '',
    },
    columns: [
      { data: 'code', render: $.fn.dataTable.render.text() },
      { data: 'category.name', render: $.fn.dataTable.render.text() },
      { data: 'type_product.name', render: $.fn.dataTable.render.text() },
      { data: 'product' },
      { data: 'description', render: $.fn.dataTable.render.text() },
      { data: 'quantity' },
      { data: 'cost' },
      { data: 'price_dl_wholesale' },
      { data: 'price_dl' },
      { data: 'price_bs' },
      { data: 'id' },
    ],
    dom: '<"myCustomClass"f>rt<"bottom"lp><"clear">',
    fnDrawCallback: function () {
      $("input[type='search']").attr('id', 'searchBox');
      $("input[type='search']").attr('autocomplete', 'off');
      $("select[name='data_length'], #searchBox").removeClass('input-sm');
      $('#searchBox').css('width', '350px');
      // No quitar el foco al que está usando los filtros
      if (!$(document.activeElement).closest('#productFilters').length) $('#searchBox').focus();
      $('#data').removeClass('dataTables_filter');
      updateProductCount();
    },
    columnDefs: [
      {
        targets: [-8],
        orderable: true,
        render: function (data, type, row) {
          let quantity = '<span>' + escapeHtml(row.brand) + ' ' + escapeHtml(data) + warrantyLabel(row.warranty_days) + '</span>';
          return quantity;
        },
      },
      {
        targets: [-6],
        class: 'text-center',
        orderable: false,
        render: function (data, type, row) {
          // Los servicios de taller no usan inventario: la cantidad no aplica
          let value = row.is_service ? '-' : data;
          return `<span class="${row.css}" style="width: 30px;">${value}</span>`;
        },
      },
      {
        targets: [-2, -3],
        class: 'text-center',
        orderable: true,
        render: $.fn.dataTable.render.number('.', ',', 2),
      },
      {
        // Costo y precio al mayor no aplican a los servicios de taller
        targets: [-4, -5],
        class: 'text-center',
        orderable: true,
        render: function (data, type, row) {
          if (row.is_service && type === 'display') {
            return '<span class="badge badge-secondary fill-available text-light pointer-1" style="width: 30px;">-</span>';
          }
          return $.fn.dataTable.render.number('.', ',', 2).display(data);
        },
      },
      {
        targets: [-1],
        class: 'text-center',
        orderable: false,
        render: function (data, type, row) {
          let buttons =
            '<a href="#" rel="edit" data-title="Editar datos" type="button" class="btn btn-warning btn-smp btn-flat"><i class="fas text-dark fa-edit"></i></a> ';
          if (row.is_service) {
            buttons +=
              '<span data-title="Los servicios no usan inventario" style="display: inline-block;"><a href="#" rel="increase" aria-disabled="true" tabindex="-1" type="button" class="btn btn-info btn-smp btn-flat disabled" style="pointer-events: none; opacity: 0.5;"><i class="fas text-dark fa-plus"></i></a></span> ';
          } else {
            buttons +=
              '<a href="#" rel="increase" data-title="Incrementar" type="button" class="btn btn-info btn-smp btn-flat"><i class="fas text-dark fa-plus"></i></a> ';
          }
          buttons +=
            '<a href="#" rel="delete" data-title="Eliminar" type="button" class="btn btn-danger btn-smp btn-flat"><i class="fas text-dark fa-trash-alt"></i></a> ';
          return buttons;
        },
      },
    ],
  });
}

$(function () {
  let btn =
    '<a href="/panel/productos/inventario/pdf/" target="_blank" class="btn btn-outline-info"><i class="fas fa-file-pdf"></i> Reporte de Inventario</a>';
  document.getElementById('btn-report').innerHTML = btn;

  $(function () {
    let btn_wholesale = '<button type="button" class="btn btn-outline-info" data-toggle="modal" onclick="" data-target="#modalDownloadWholesalePriceList">' +
              '<i class="fas fa-arrow-circle-down"></i> Lista de Precios al Mayor</button>';
              
    document.getElementById('btn-report-wholesale').innerHTML = btn_wholesale;
  });

  modal_title = $('.modal-title');
  getData();

  if ($('input[name="group"]').val() == 1) {
    tbProduct.column(-1).visible(false);
    tbProduct.column(-4).visible(false);
    tbProduct.column(-5).visible(false);
  }

  $('.btnAdd').on('click', function () {
    $('form')[0].reset();
    modal_title.find('#span_modal_title').html('Agregar Producto');
    modal_title
      .find('#i_modal_title')
      .removeClass()
      .addClass('fas text-primary fa-plus');
    document.getElementById('btn_submit').innerHTML =
      '<i class="fas fa-save"></i> Guardar';
    $('input[name="action"]').val('add');
    $('input[name="sede"]').val(sede);
    $('#modalProduct').modal('show');
  });

  $('.btnAddCategory').on('click', function () {
    $('form')[1].reset();
    $('input[name="sede"]').val(sede);
    $('input[name="action"]').val('addCategory');
    $('#modalCategory').modal('show');
  });

  $('.btnAddType').on('click', function () {
    $('form')[2].reset();
    $('input[name="sede"]').val(sede);
    $('input[name="action"]').val('addType');
    $('#modalType').modal('show');
  });

  $('#data tbody')
    .on('click', 'a[rel="edit"]', function () {
      $('form')[0].reset();
      modal_title.find('#span_modal_title').html('Editar Producto');
      modal_title
        .find('#i_modal_title')
        .removeClass()
        .addClass('fas text-primary fa-edit');
      document.getElementById('btn_submit').innerHTML =
        '<i class="fas fa-sync"></i> Actualizar';
      let tr = tbProduct.cell($(this).closest('td, li')).index();
      let data = tbProduct.row(tr.row).data();
      $('input[name="sede"]').val(sede);
      $('input[name="action"]').val('edit');
      $('input[name="id"]').val(data.id);
      $('input[name="code"]').val(data.code);
      $('select[name="category"]').val(data.category.id);
      $('select[name="type_product"]').val(data.type_product.id);
      $('input[name="product"]').val(data.product);
      $('input[name="brand"]').val(data.brand);
      $('textarea[name="description"]').val(data.description);
      $('input[name="quantity"]').val(data.quantity);
      $('input[name="warranty_days"]').val(data.warranty_days);
      $('.formProduct').data('qtyOriginal', data.quantity);
      $('input[name="cost"]').val(data.cost);
      $('input[name="price_dl"]').val(data.price_dl);
      $('input[name="price_dl_wholesale"]').val(data.price_dl_wholesale);
      $('input[name="price_bs"]').val(data.price_bs);
      $('input[name="is_wholesale_enabled"]').prop('checked', data.is_wholesale_enabled);
      applyServiceCategory('.formProduct');
      $('#modalProduct').modal('show');
    })
    .on('click', 'a[rel="increase"]', function () {
      if ($(this).hasClass('disabled')) return false;
      $('form')[3].reset();
      let tr = tbProduct.cell($(this).closest('td, li')).index();
      let data = tbProduct.row(tr.row).data();
      $('input[name="sede"]').val(sede);
      $('input[name="id"]').val(data.id);
      $('input[name="action"]').val('IncreaseProduct');
      $('input[name="name_product"]').val(
        `${data.brand} ${data.product} (${data.type_product.name})`
      );
      $('input[name="dsp-inventary"]').val(data.quantity);
      $('#modalIncreaseProduct').modal('show');
    })
    .on('click', 'a[rel="delete"]', function () {
      let tr = tbProduct.cell($(this).closest('td, li')).index();
      let data = tbProduct.row(tr.row).data();
      let parameters = new FormData();
      parameters.append('sede', sede);
      parameters.append('action', 'delete');
      parameters.append('id', data.id);
      submit_with_ajax_msj(
        window.location.pathname,
        'Notificación',
        '¿Estas seguro de realizar eliminar el siguiente registro?',
        parameters,
        function () {
          alertSweetSuccess('Listado de Productos actualizado');
          tbProduct.ajax.reload(null, false);
        }
      );
    });

  $('.formProduct').on('submit', function (e) {
    e.preventDefault();
    convertToUpperCase();
    let parameters = new FormData(this);
    let qtyOriginal = $(this).data('qtyOriginal');
    if (parameters.get('action') === 'edit' && qtyOriginal !== undefined) {
      parameters.append('quantity_original', qtyOriginal);
    }
    submit_with_ajax(window.location.pathname, parameters, function () {
      $('#modalProduct').modal('hide');
      alertSweetSuccess('Listado de Productos actualizado');
      tbProduct.ajax.reload(null, false);
    });
  });

  $('.formCategory').on('submit', function (e) {
    e.preventDefault();
    convertToUpperCase();
    let parameters = new FormData(this);
    submit_with_ajax(window.location.pathname, parameters, function () {
      $('#modalCategory').modal('hide');
      alertSweetSuccess('Nueva categoría registrada');
      setTimeout(window.location.reload(), 5000);
    });
  });

  $('.formType').on('submit', function (e) {
    e.preventDefault();
    convertToUpperCase();
    let parameters = new FormData(this);
    submit_with_ajax(window.location.pathname, parameters, function () {
      $('#modalType').modal('hide');
      alertSweetSuccess('Nuevo tipo de producto registrado');
      setTimeout(window.location.reload(), 5000);
    });
  });

  $('.formIncreaseProduct').on('submit', function (e) {
    e.preventDefault();
    let parameters = new FormData(this);
    submit_with_ajax(window.location.pathname, parameters, function () {
      $('#modalIncreaseProduct').modal('hide');
      alertSweetSuccess('Actualizado con éxito');
      tbProduct.ajax.reload(null, false);
    });
  });
});

// ---- Filtros de la tabla (se aplican sobre los productos ya cargados) ----
function productFilterPasses(row) {
  let category = $('#filterCategory').val();
  let type = $('#filterType').val();
  let brand = $('#filterBrand').val();
  let stock = $('#filterStock').val();
  if (category && String(row.category.id) !== category) return false;
  if (type && String(row.type_product.id) !== type) return false;
  if (brand && row.brand !== brand) return false;
  // Los servicios de taller no usan inventario: solo cuentan en "Servicios de taller"
  if (stock === 'low' && !row.low_stock) return false;
  if (stock === 'out' && (row.is_service || parseFloat(row.quantity) > 0)) return false;
  if (stock === 'in' && (row.is_service || !(parseFloat(row.quantity) > 0))) return false;
  if (stock === 'services' && !row.is_service) return false;
  return true;
}

$.fn.dataTable.ext.search.push(function (settings, searchData, index, rowData) {
  if (settings.nTable.id !== 'data') return true;
  return productFilterPasses(rowData);
});

function fillFilter(select, entries, allLabel) {
  let current = select.val();
  select.empty().append($('<option>').val('').text(allLabel));
  entries.forEach(function (e) {
    select.append($('<option>').val(e.value).text(e.text));
  });
  if (select.find('option').filter(function () { return this.value === current; }).length) select.val(current);
}

// Llena categoría, tipo y marca con los valores que existen en la tabla
function refreshFilterOptions() {
  let categories = {}, types = {}, brands = {};
  tbProduct.rows().data().each(function (row) {
    categories[row.category.id] = row.category.name;
    types[row.type_product.id] = row.type_product.name;
    if (row.brand) brands[row.brand] = row.brand;
  });
  let toEntries = (map, byValue) =>
    Object.keys(map).map((k) => ({ value: k, text: map[k] })).sort((a, b) => a.text.localeCompare(b.text, 'es'));
  fillFilter($('#filterCategory'), toEntries(categories), 'Todas');
  fillFilter($('#filterType'), toEntries(types), 'Todos');
  fillFilter($('#filterBrand'), toEntries(brands), 'Todas');
}

function updateProductCount() {
  if (!tbProduct) return;
  let shown = tbProduct.rows({ search: 'applied' }).count();
  let total = tbProduct.rows().count();
  $('#productCount').text(shown === total ? `${total} productos` : `${shown} de ${total} productos`);
}

$(function () {
  $('#data').on('xhr.dt', function () {
    // Las opciones se arman cuando ya están cargados los datos
    setTimeout(refreshFilterOptions, 0);
  });
  $('#filterCategory, #filterType, #filterBrand, #filterStock').on('change', function () {
    tbProduct.draw();
  });
  $('#btnClearFilters').on('click', function () {
    $('#filterCategory, #filterType, #filterBrand, #filterStock').val('');
    tbProduct.search('').draw();
  });
});

function closeModal() {
  $('#modalDownloadWholesalePriceList').modal('hide');
  const warningDiv = document.getElementById('discountChangedWarning');
  warningDiv.style.display = 'none';

}