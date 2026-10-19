var tbClient;
var modal_title;
var sede = localStorage.getItem('sede');

function getData() {
  tbClient = $('#data').DataTable({
    ordering: true,
    searching: true,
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
    dom: '<"myCustomClass"f>rt<"bottom"lp><"clear">',
    fnDrawCallback: function () {
      $("input[type='search']").attr('id', 'searchBox');
      $("input[type='search']").attr('autocomplete', 'off');
      $("select[name='data_length'], #searchBox").removeClass('input-sm');
      $('#searchBox').css('width', '350px').focus();
      $('#data').removeClass('dataTables_filter');
    },
    columns: [
      { data: 'names', render: $.fn.dataTable.render.text() },
      { data: 'ci' },
      { data: 'address', render: $.fn.dataTable.render.text() },
      { data: 'contact', render: $.fn.dataTable.render.text() },
      { data: 'contact' },
    ],
    columnDefs: [
      {
        targets: [-4],
        orderable: true,
        render: function (data, type, row) {
          let client = escapeHtml(row.identity) + '-' + escapeHtml(data);
          return client;
        },
      },
      {
        targets: [-1],
        class: 'text-center',
        orderable: false,
        render: function (data, type, row) {
          let buttons =
            '<a href="#" rel="edit" data-title="Editar" class="btn btn-warning btn-smp btn-flat"><i class="fas text-dark fa-edit"></i></a> ';
          buttons +=
            '<a href="#" rel="vehicles" data-title="Vehículos" class="btn btn-info btn-smp btn-flat"><i class="fas text-dark fa-car"></i></a> ';
          buttons +=
            '<a href="#" rel="delete" data-title="Eliminar" type="button" class="btn btn-danger btn-smp btn-flat"><i class="fas text-dark fa-trash-alt"></i></a>';
          return buttons;
        },
      },
    ],
    initComplete: function (settings, json) {},
  });
}

$(function () {
  modal_title = $('.modal-title');
  $('#i_card_title').removeClass().addClass('text-dark fas fa-user-friends');

  getData();

  $('.btnAdd').on('click', function () {
    $('input[name="sede"]').val(sede);
    $('input[name="action"]').val('add');
    modal_title.find('span').html('Nuevo cliente');
    document.getElementById('btn_submit').innerHTML =
      '<i class="fas fa-save"></i> Guardar';
    modal_title
      .find('#i_modal_title')
      .removeClass()
      .addClass('fas text-primary fa-plus');
    $('form')[0].reset();
    $('#modalClient').modal('show');
  });

  $('#data tbody')
    .on('click', 'a[rel="edit"]', function () {
      modal_title.find('span').html('Editar datos del cliente');
      modal_title
        .find('#i_modal_title')
        .removeClass()
        .addClass('fas text-primary fa-edit');
      document.getElementById('btn_submit').innerHTML =
        '<i class="fas fa-sync"></i> Actualizar';
      let tr = tbClient.cell($(this).closest('td, li')).index();
      let data = tbClient.row(tr.row).data();
      $('input[name="sede"]').val(sede);
      $('input[name="action"]').val('edit');
      $('input[name="id"]').val(data.id);
      $('select[name="identity"]').val(data.identity);
      $('input[name="names"]').val(data.names);
      $('input[name="ci"]').val(data.ci);
      $('input[name="address"]').val(data.address);
      $('input[name="contact"]').val(data.contact);
      $('#modalClient').modal('show');
    })
    .on('click', 'a[rel="vehicles"]', function () {
      let tr = tbClient.cell($(this).closest('td, li')).index();
      let data = tbClient.row(tr.row).data();
      $('#vehicleClientId').val(data.id);
      $('#vehiclesClientName').text(data.names);
      resetVehicleForm();
      loadVehicles();
      $('#modalVehicles').modal('show');
    })
    .on('click', 'a[rel="delete"]', function () {
      let tr = tbClient.cell($(this).closest('td, li')).index();
      let data = tbClient.row(tr.row).data();
      let parameters = new FormData();
      parameters.append('sede', sede);
      parameters.append('action', 'delete');
      parameters.append('id', data.id);
      submit_with_ajax_msj(
        window.location.pathname,
        'Notificación',
        '¿Está seguro de eliminar este registro?',
        parameters,
        function () {
          alertSweetSuccess('Listado de clientes actualizado');
          setTimeout(tbClient.ajax.reload(), 5000);
        }
      );
    });

  $('form').on('submit', function (e) {
    e.preventDefault();
    convertToUpperCase();
    let parameters = new FormData(this);
    submit_with_ajax(window.location.pathname, parameters, function () {
      $('#modalClient').modal('hide');
      alertSweetSuccess('Listado de clientes actualizado');
      setTimeout(tbClient.ajax.reload(), 5000);
    });
  });
});

// ---- Vehículos del cliente ----
function vehicleParams(action) {
  let parameters = new FormData();
  parameters.append('action', action);
  parameters.append('client_id', $('#vehicleClientId').val());
  return parameters;
}

function resetVehicleForm() {
  $('#vehicleId').val(0);
  $('#id_plate, #id_brand, #id_model, #id_features').val('');
  $('#id_plate').prop('readonly', false);
  $('#vehicleFindNote').hide().text('');
  $('#vehicleFormTitle').text('Asociar vehículo');
  $('#btnSaveVehicle').html('<i class="fas fa-save"></i> Asociar');
  $('#btnNewVehicle').hide();
}

function loadVehicles() {
  submit_with_ajax(window.location.pathname, vehicleParams('vehicles'), function (rows) {
    let html = '';
    if (!rows.length) {
      html = '<tr><td colspan="5" class="text-center text-muted">Este cliente no tiene vehículos asociados</td></tr>';
    }
    $.each(rows, function (i, v) {
      html += '<tr data-id="' + v.id + '">' +
        '<td>' + escapeHtml(v.plate) + '</td>' +
        '<td>' + escapeHtml(v.brand) + '</td>' +
        '<td>' + escapeHtml(v.model) + '</td>' +
        '<td>' + escapeHtml(v.features) + '</td>' +
        '<td class="text-center">' +
        '<a href="#" rel="editVehicle" data-title="Editar" class="btn btn-warning btn-sm"><i class="fas text-dark fa-edit"></i></a> ' +
        '<a href="#" rel="removeVehicle" data-title="Quitar del cliente" class="btn btn-danger btn-sm"><i class="fas text-dark fa-unlink"></i></a>' +
        '</td></tr>';
    });
    $('#tableVehicles tbody').html(html).data('rows', rows);
  });
}

$(function () {
  $('#btnFindVehicle').on('click', function () {
    let parameters = vehicleParams('findvehicle');
    parameters.append('plate', $('#id_plate').val());
    submit_with_ajax(window.location.pathname, parameters, function (res) {
      if (res.found) {
        $('#id_brand').val(res.vehicle.brand);
        $('#id_model').val(res.vehicle.model);
        $('#id_features').val(res.vehicle.features);
        $('#vehicleFindNote').show().text(
          res.associated
            ? 'Este vehículo ya está asociado a este cliente.'
            : 'Este vehículo ya existe en el sistema: se asociará a este cliente.'
        );
      } else {
        $('#vehicleFindNote').show().text('Placa nueva: complete los datos del vehículo.');
      }
    });
  });

  $('#btnSaveVehicle').on('click', function () {
    convertToUpperCase();
    let editing = parseInt($('#vehicleId').val()) > 0;
    let parameters = vehicleParams(editing ? 'editvehicle' : 'addvehicle');
    parameters.append('vehicle_id', $('#vehicleId').val());
    parameters.append('plate', $('#id_plate').val());
    parameters.append('brand', $('#id_brand').val());
    parameters.append('model', $('#id_model').val());
    parameters.append('features', $('#id_features').val());
    submit_with_ajax(window.location.pathname, parameters, function () {
      alertSweetSuccess(editing ? 'Vehículo actualizado' : 'Vehículo asociado');
      resetVehicleForm();
      loadVehicles();
    });
  });

  $('#btnNewVehicle').on('click', resetVehicleForm);

  $('#tableVehicles tbody')
    .on('click', 'a[rel="editVehicle"]', function (e) {
      e.preventDefault();
      let id = $(this).closest('tr').data('id');
      let v = $('#tableVehicles tbody').data('rows').find((r) => r.id == id);
      $('#vehicleId').val(v.id);
      $('#id_plate').val(v.plate);
      $('#id_brand').val(v.brand);
      $('#id_model').val(v.model);
      $('#id_features').val(v.features);
      $('#vehicleFindNote').hide().text('');
      $('#vehicleFormTitle').text('Editar vehículo (los cambios aplican a todos los clientes asociados)');
      $('#btnSaveVehicle').html('<i class="fas fa-sync"></i> Actualizar');
      $('#btnNewVehicle').show();
    })
    .on('click', 'a[rel="removeVehicle"]', function (e) {
      e.preventDefault();
      let parameters = vehicleParams('removevehicle');
      parameters.append('vehicle_id', $(this).closest('tr').data('id'));
      submit_with_ajax_msj(
        window.location.pathname,
        'Notificación',
        '¿Quitar este vehículo del cliente? El vehículo no se elimina del sistema.',
        parameters,
        function () {
          alertSweetSuccess('Vehículo quitado del cliente');
          resetVehicleForm();
          loadVehicles();
        }
      );
    });
});
