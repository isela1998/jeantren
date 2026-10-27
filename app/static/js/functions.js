function message_error(obj) {
  contentStr = '';
  error = obj;
  alertSweetErrorProducts(error);
}

function submit_with_ajax_msj(url, title, content, parameters, callback) {
  $.confirm({
    theme: 'material',
    title: title,
    icon: 'fa fa-info',
    content: content,
    columnClass: 'small',
    typeAnimated: true,
    cancelButtonClass: 'btn-primary',
    draggable: true,
    dragWindowBorder: false,
    buttons: {
      info: {
        text: 'Si',
        btnClass: 'btn-outline-info',
        action: function () {
          $.ajax({
            url: url,
            type: 'POST',
            data: parameters,
            dataType: 'json',
            processData: false,
            contentType: false,
          })
            .done(function (data) {
              if (!data.hasOwnProperty('error')) {
                callback(data);
                return false;
              } else {
                message_error(data.error);
              }
            })
            .fail(function (jqXHR, textStatus, errorThrown) {
              alert(textStatus + ': ' + errorThrown);
            })
            .always(function (data) {});
        },
      },
      danger: {
        text: 'No',
        btnClass: 'btn-red',
        action: function () {},
      },
    },
  });
}

function submit_with_ajax(url, parameters, callback) {
  $.ajax({
    url: url,
    type: 'POST',
    data: parameters,
    dataType: 'json',
    processData: false,
    contentType: false,
  })
    .done(function (data) {
      if (!data.hasOwnProperty('error')) {
        callback(data);
        return false;
      } else {
        message_error(data.error);
      }
    })
    .fail(function (jqXHR, textStatus, errorThrown) {
      message_error(textStatus + ': ' + errorThrown);
      alert();
    });
}

function submit_with_ajax_with_error(url, parameters, callback, error_callback) {
    $.ajax({
        url: url,
        type: 'POST',
        data: parameters,
        dataType: 'json',
        processData: false,
        contentType: false,
    })
    .done(function (data) {
        if (!data.hasOwnProperty('error')) {
            callback(data);
        } else {
            message_error(data.error);
            if (typeof error_callback === 'function') {
                error_callback(data.error);
            }
        }
    })
    .fail(function (jqXHR, textStatus, errorThrown) {
        message_error(textStatus + ': ' + errorThrown);
        if (typeof error_callback === 'function') {
            error_callback(errorThrown);
        }
    });
}

function alert_action(title, content, callback, cancel) {
  $.confirm({
    theme: 'material',
    title: title,
    icon: 'fa fa-info',
    content: content,
    columnClass: 'small',
    typeAnimated: true,
    cancelButtonClass: 'btn-primary',
    draggable: true,
    dragWindowBorder: false,
    buttons: {
      info: {
        text: 'Si',
        btnClass: 'btn-primary',
        action: function () {
          callback();
        },
      },
      danger: {
        text: 'No',
        btnClass: 'btn-red',
        action: function () {
          cancel();
        },
      },
    },
  });
}

function alertSweetErrorProducts(title) {
  const Toast = Swal.mixin({
    toast: true,
    position: 'botoom-end',
    showConfirmButton: false,
    timer: 2000,
    timerProgressBar: true,
    didOpen: (toast) => {
      toast.addEventListener('mouseenter', Swal.stopTimer);
      toast.addEventListener('mouseleave', Swal.resumeTimer);
    },
  });

  Toast.fire({
    icon: 'warning',
    title: title,
  });
}

function moduleInProcess() {
  const Toast = Swal.mixin({
    toast: true,
    position: 'botoom-end',
    showConfirmButton: false,
    timer: 2000,
    timerProgressBar: true,
    didOpen: (toast) => {
      toast.addEventListener('mouseenter', Swal.stopTimer);
      toast.addEventListener('mouseleave', Swal.resumeTimer);
    },
  });

  Toast.fire({
    icon: 'warning',
    title: 'Falta por diseñar...',
  });
}

function alertSweetError(title) {
  const Toast = Swal.mixin({
    toast: true,
    position: 'botoom-end',
    showConfirmButton: false,
    timer: 3000,
    timerProgressBar: true,
    didOpen: (toast) => {
      toast.addEventListener('mouseenter', Swal.stopTimer);
      toast.addEventListener('mouseleave', Swal.resumeTimer);
    },
  });

  Toast.fire({
    icon: 'warning',
    title: title,
  });
}

function alertSweetSuccess(title) {
  const Toast = Swal.fire({
    position: 'center',
    icon: 'success',
    title: title,
    showConfirmButton: false,
    timerProgressBar: true,
    timer: 2000,

    didOpen: (toast) => {
      toast.addEventListener('mouseenter', Swal.stopTimer);
      toast.addEventListener('mouseleave', Swal.resumeTimer);
    },
  });
}

function alertSuccess(title) {
  Swal.fire({
    position: 'center',
    icon: 'success',
    title: title,
    showConfirmButton: false,
    timer: 1000,
  });
}

$(function () {
  $('.inputNumberFormat').on('click', function () {
    $(this).select();
  });
});

$(function () {
  $('.inputNumbers').on('click', function () {
    $(this).select();
  });
});

function convertToUpperCase() {
  $('.UpperCase').each(function () {
    this.value = this.value.toUpperCase();
  });
}

function viewText() {
  $('.text-hide').removeClass('text-hide');
}

$(function () {
  if (document.body.classList.contains('sidebar-collapse')) {
  } else {
  }
});

// Escapa texto de usuario antes de insertarlo como HTML (previene XSS).
function escapeHtml(value) {
  return String(value === null || value === undefined ? '' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

// Texto corto de garantía para mostrar junto al producto: ' (Gar. 30d)'. Vacío si no tiene garantía.
function warrantyLabel(days) {
  let d = parseInt(days) || 0;
  return d > 0 ? ' (Gar. ' + d + 'd)' : '';
}

// Formulario de producto: los servicios de taller no usan inventario ni tienen costo ni precio al mayor.
// Con una categoría de servicio esos campos quedan deshabilitados en 0 (readonly para que se envíe el 0).
function applyServiceCategory(form) {
  let $form = $(form);
  let ids = (window.SERVICE_CATEGORY_IDS || []).map(String);
  let isService = ids.indexOf(String($form.find('select[name="category"]').val())) !== -1;
  $form.find('input[name="cost"], input[name="price_dl_wholesale"], input[name="quantity"]').each(function () {
    let $input = $(this);
    if (isService) {
      if (!$input.prop('readonly')) $input.data('prevValue', $input.val());
      $input.val(0).prop('readonly', true).addClass('bg-light').attr('tabindex', -1);
    } else if ($input.prop('readonly')) {
      let prev = $input.data('prevValue');
      if (prev !== undefined) $input.val(prev);
      $input.prop('readonly', false).removeClass('bg-light').removeAttr('tabindex');
    }
  });
  $form.find('input[name="is_wholesale_enabled"]').each(function () {
    if (isService) $(this).prop('checked', false);
    $(this).prop('disabled', isService);
  });
}

$(document).on('change', '.formProduct select[name="category"]', function () {
  applyServiceCategory($(this).closest('form'));
});

// Después de limpiar el formulario hay que volver a evaluar la categoría
$(document).on('reset', '.formProduct', function () {
  let form = this;
  $(form).find('input[name="cost"], input[name="price_dl_wholesale"], input[name="quantity"]').removeData('prevValue');
  setTimeout(function () {
    applyServiceCategory(form);
  }, 0);
});
