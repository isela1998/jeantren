var tableProducts;
var tablePendingChanges;
var sede = localStorage.getItem('sede');
var sede_id = 0;
var client;

function validatePay() {
    let pay1 = 0;
    let pay2 = 0;
    let pay3 = 0;

    let received1 = parseFloat($('input[name="received"]').val()) || 0;
    let received2 = parseFloat($('input[name="received1"]').val()) || 0;
    let received3 = parseFloat($('input[name="received2"]').val()) || 0;
    let totalReceived = 0;

    let option1 = $('select[name="method_pay"] option:selected').text();
    let option2 = $('select[name="method_pay1"] option:selected').text();
    let option3 = $('select[name="method_pay2"] option:selected').text();

    if (option1.includes('$')) {
      pay1 = received1;
    } else if (option1.includes('Bs')) {
      pay1 = received1 / sales.items.dolar1;
    }

    if (option2.includes('$')) {
      pay2 = received2;
    } else if (option2.includes('Bs')) {
      pay2 = received2 / sales.items.dolar1;
    }

    if (option3.includes('$')) {
      pay3 = received3;
    } else if (option3.includes('Bs')) {
      pay3 = received3 / sales.items.dolar1;
    }

    totalReceived = pay1 + pay2 + pay3;
    return totalReceived;
}

function getDifference() {
    let differenceDl = 0;
    let differenceBs = 0;
    
    let totalInvoice = sales.items.total;
    let totalReceived = validatePay();

    differenceDl = totalInvoice - totalReceived;
    differenceBs = differenceDl * sales.items.dolar1;

    $('input[name="totalDlR"]').val((Number(differenceDl) || 0).toFixed(2));
    $('input[name="totalBsR"]').val((Number(differenceBs) || 0).toFixed(2));

    if (differenceDl.toFixed(2) == 0 || differenceDl < 0) return true;
    else return false;
}

// Productos eliminados del inventario que llegaron en un presupuesto: se muestran pero no se facturan
function activeProducts() {
  return sales.items.products.filter(function (p) {
    return !p.deleted;
  });
}

function salesPayload() {
  return Object.assign({}, sales.items, { products: activeProducts() });
}

function ejecutarEnvioVenta(formElement, btnSubmit) {
    btnSubmit.prop('disabled', true).html('<i class="fas fa-spinner fa-spin"></i> Procesando...');
    $('input[name="request"]').val(1);
    
    $('#id_received, #id_received1, #id_received2').prop('disabled', false);

    let parameters = new FormData(formElement);
    parameters.append('sales', JSON.stringify(salesPayload()));
    parameters.append('action', 'add');
    parameters.append('sede', sede);

    submit_with_ajax_with_error(
      window.location.pathname,
      parameters,
      function (response) {
        alertSweetSuccess('Venta registrada con Éxito');
        setTimeout(function () {
            if (window.BUDGET_ID) {
              // El presupuesto ya quedó facturado: volver al listado de presupuestos
              window.location.href = '/panel/presupuesto/listado/';
              return;
            }
            window.location.reload();
            location.href = '#top';
        }, 1500);
        location.href = '#top';
      },
      function (error) {
        btnSubmit.prop('disabled', false).text('Registrar Venta');
      }
    );
}

// ---- Venta con Cashea: los precios llevan el recargo configurado en el método Cashea ----
function casheaActive() {
  return $('#cashea_prices').is(':checked') && window.CASHEA_PERCENT != null;
}

// Precio con recargo en centavos enteros, redondeando .5 hacia arriba (igual que el servidor)
function casheaPriceOf(base) {
  let pct = Math.round(parseFloat(window.CASHEA_PERCENT) * 100);
  let cents = Math.round(parseFloat(base) * 100);
  return Math.floor((cents * (10000 + pct) + 5000) / 10000) / 100;
}

// Precio sin recargo de un producto del carrito (el del presupuesto o el actual, según lo elegido)
function basePriceOf(item) {
  if (item.price_source === 'budget' && item.budget_price_dl !== undefined) return parseFloat(item.budget_price_dl);
  if (item.current_price_dl !== undefined) return parseFloat(item.current_price_dl);
  return parseFloat(item.base_price_dl !== undefined ? item.base_price_dl : item.price_dl);
}

// Deja el precio mostrado del producto según la casilla Cashea
function applyCasheaPrice(item) {
  let base = basePriceOf(item);
  let price = casheaActive() ? casheaPriceOf(base) : base;
  item.price_dl = price.toFixed(2);
  item.price_bs = (price * (parseFloat(sales.items.dolar1) || 0)).toFixed(2);
}

// Process for calculating invoice totals
var sales = {
  items: {
    subtotal: 0.0,
    discount: 0.0,
    iva: 0.0,
    total: 0.0,
    dolar1: 0.0,
    products: [],
  },
  calculate_invoice: function () {
    let subtotal = 0.0;
    let subtotalBs = 0.0;
    
    // Calcular la sumatoria base de productos en Bs
    $.each(this.items.products, function (pos, dict) {
      dict.subtotal = dict.quantity * parseFloat(dict.price_bs);
      subtotal += dict.subtotal;
    });

    let baseTotalDl = subtotal / this.items.dolar1;

    let inputDiscount = parseFloat($('input[name="discount"]').val()) || 0.0;
    this.items.discount = inputDiscount;

    this.items.total = baseTotalDl - this.items.discount;
    if (this.items.total < 0) this.items.total = 0.0;

    subtotalBs = this.items.total * this.items.dolar1;

    $('input[name="quantity_dolars"]').val((Number(this.items.total) || 0).toFixed(2));
    $('input[name="total"]').val((Number(subtotalBs) || 0).toFixed(2));
  },
  add: function (item) {
    this.items.products.push(item);
    this.list();
  },
  list: function () {
    this.calculate_invoice();
    if (typeof syncWorkshop === 'function') syncWorkshop();
    
    if (typeof getDifference === 'function') {
        getDifference();
    };

    tableProducts = $('#tableProducts').DataTable({
      responsive: false,
      autoWidth: false,
      destroy: true,
      data: this.items.products,
      columns: [
        { data: 'brand' },
        { data: 'product' },
        { data: 'price_dl' },
        { data: 'quantity' },
        { data: 'subtotal' },
      ],
      searching: false,
      columnDefs: [
        {
          targets: [0],
          class: 'text-center tdLarger',
          orderable: false,
          render: function (data, type, row) {
            return '<a rel="remove" class="btn color2 btn-sm"><i class="fas fa-trash-alt"></i></a>';
          },
        },
        {
          targets: [-4],
          class: 'text-left tdLarger',
          orderable: false,
          render: function (data, type, row, meta) {
            let badge = '';
            if (row.deleted) {
              badge = ' <span class="badge badge-danger">Producto no existe</span>';
            } else if (!row.category.is_workshop_service && parseFloat(row.quantity) > parseFloat(row.initial)) {
              badge = ` <span class="badge badge-warning">Stock insuficiente (hay ${row.initial})</span>`;
            }
            let priceNote = '';
            if (!row.deleted && row.budget_price_dl !== undefined && parseFloat(row.budget_price_dl) !== parseFloat(row.current_price_dl)) {
              if (row.price_source === 'budget') {
                priceNote = `<br><small class="text-warning"><i class="fas fa-exclamation-triangle"></i> Precio actual: $${row.current_price_dl} <a href="#" rel="useCurrentPrice">Actualizar</a></small>`;
              } else {
                priceNote = `<br><small class="text-info">Actualizado (presupuesto: $${row.budget_price_dl}) <a href="#" rel="useBudgetPrice">Volver</a></small>`;
              }
            }
            return `<span class="pointer-1 product-name" data-title="${row.category.is_workshop_service ? 'Servicio (sin inventario)' : 'Stock: ' + row.initial}"> ${escapeHtml(row.category.name)} - ${escapeHtml(row.brand)} ${escapeHtml(row.product)} (${escapeHtml(row.type_product.name)})${warrantyLabel(row.warranty_days)}</span>${badge}${priceNote}`;
          },
        },
        {
          targets: [-3],
          class: 'text-center tdLarger',
          orderable: false,
          render: function (data, type, row) {
            return $.fn.dataTable.render.number(',', '.', 2).display(data);
          },
        },
        {
          targets: [-2],
          class: 'text-center tdLarger',
          orderable: false,
          render: function (data, type, row) {
            return `<input type="text" onclick="selectThis(this)" name="quantity" style="width: 60px;" class="form-control form-control-sm input-sm text-center" autocomplete="off" value="${row.quantity}">`;
          },
        },
        {
          targets: [-1],
          class: 'text-right tdLarger',
          orderable: false,
          render: $.fn.dataTable.render.number(',', '.', 2),
        },
      ],
      rowCallback(row, data, displayNum, displayIndex, dataIndex) {
        const $input = $(row).find('input[name="quantity"]');
        if (data.deleted) {
          $input.val(0).prop('disabled', true);
          $(row).addClass('text-muted');
          return;
        }
        let maxVal = parseFloat(data.initial) || 0;
        // Los servicios de taller no usan inventario: sin límite de cantidad
        if (data.category.is_workshop_service) maxVal = 100000;
        // Presupuesto con más cantidad que el stock: se respeta lo presupuestado; el servidor valida al facturar
        if (data.budget_quantity !== undefined) maxVal = Math.max(maxVal, parseFloat(data.budget_quantity) || 0);
        const product = $(row).find('span.product-name').text().trim();

        const tieneDecimales = (maxVal % 1 !== 0);
        const calculatedStep = tieneDecimales ? 0.001 : 1;

        let cantidadActual = parseFloat(data.quantity) || 1;
        if (cantidadActual % 1 === 0) {
            $input.val(parseInt(cantidadActual));
        } else {
            $input.val(cantidadActual.toFixed(3));
        }

        $input.TouchSpin({
            min: 0.000,
            max: maxVal,
            step: calculatedStep,
            forcestepdivisibility: 'none',
            decimals: 3,
            boostat: 5,
            maxboostedstep: 10
        }).on('change touchspin.on.stopspin blur keyup', function (e) {
            if (e.namespace === 'dt') return;

            let val = parseFloat($(this).val());
            if (isNaN(val)) val = 0;

            if (val > maxVal) {
              Swal.fire({
                  position: 'center',
                  icon: 'warning',
                  title: 'Stock Limitado',
                  text: `La cantidad solicitada para "${product}" supera el inventario. Se ha ajustado automáticamente al máximo disponible: ${maxVal}`,
                  confirmButtonText: 'Entendido',
                  confirmButtonColor: '#3085d6',
                  allowOutsideClick: false,
                  allowEscapeKey: false
              });
              val = maxVal;
              $(this).val(val);
            }

            if (val < 0) val = 0;

            if (e.type !== 'keyup') {
                if (val % 1 !== 0) {
                    $(this).val(val.toFixed(3));
                } else {
                    $(this).val(parseInt(val)); // Si es entero, limpia los .000 para que se vea impecable
                }
            }

            data.quantity = val; 
            data.subtotal = data.quantity * parseFloat(data.price_bs);
            
            sales.calculate_invoice();

            let formatoSubtotal = (Number(data.subtotal) || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            $(row).find('td').eq(4).text(formatoSubtotal);

            if (typeof getDifference === 'function') {
                getDifference();
            }
        });
      },
      initComplete: function (settings, json) {},
    });
  },
};

$(function () {
  optionsTypeSale();

  // La casilla solo existe si hay un método de pago Cashea configurado
  if (window.CASHEA_PERCENT != null) {
    $('#cashea_prices').siblings('label').text(`Venta con Cashea (+${window.CASHEA_PERCENT} %)`);
    $('#boxCasheaPrices').show();
  }
  $('#cashea_prices').on('change', function () {
    sales.items.products.forEach(function (item) {
      if (!item.deleted) applyCasheaPrice(item);
    });
    sales.list();
  });

  // Delete or handle keys on table
  $(function () {
    $('#tableProducts tbody')
      .on('click', 'a[rel="remove"]', function () {
        let tr = tableProducts.cell($(this).closest('td, li')).index();
        sales.items.products.splice(tr.row, 1);
        sales.list();
      })
      .on('click', 'a[rel="useCurrentPrice"], a[rel="useBudgetPrice"]', function (e) {
        e.preventDefault();
        let tr = tableProducts.cell($(this).closest('td, li')).index();
        let prod = sales.items.products[tr.row];
        prod.price_source = $(this).attr('rel') === 'useCurrentPrice' ? 'current' : 'budget';
        applyCasheaPrice(prod);
        sales.list();
      })
      .on('keydown', 'input[name="quantity"]', function (e) {
        var keyCode = e.which;
        if (keyCode == 13) {
          e.preventDefault();
          return false;
        }
      });
  });

  // Default values
  $(function () {
    document.getElementById('id_received').disabled = true;
    document.getElementById('id_received1').disabled = true;
    document.getElementById('id_received2').disabled = true;

    $('.btnAddClient').on('click', function () {
      $('#formClient')[0].reset();
      $('#modalClient').modal('show');
    });

    $('.btnAdd').on('click', function () {
      $('form')[2].reset();
      document.getElementById('btn_submit').innerHTML =
        '<i class="fas fa-save"></i> Guardar';
      $('input[name="actionProducto"]').val('add');
      $('#modalProduct').modal('show');
    });

    $('.btnCashMovement').on('click', function () {
      $('.formCashMovement')[0].reset();
      $('#modalCashMovement button[type="submit"]')
        .prop('disabled', false)
        .html('<i class="fas fa-save"></i> Registrar');
      $('#modalCashMovement').modal('show');
    });

    $('select[name="method_pay"]').on('change', function () {
      let methodName = $('select[name="method_pay"] option:selected').text();
      if (this.value == 1) {
        document.getElementById('id_received').disabled = true;
        document.getElementById('id_received').value = 0.0;
      } else if(methodName.includes("($)")){
        document.getElementById('id_received').disabled = false;
        document.getElementById('id_received').value = $('input[name="totalDlR"]').val();
      } else if(methodName.includes("(Bs)")){
        document.getElementById('id_received').disabled = false;
        document.getElementById('id_received').value = $('input[name="totalBsR"]').val();
      } else document.getElementById('id_received').disabled = false;

      getDifference();
      updateCasheaField();
    });

    $('select[name="method_pay1"]').on('change', function () {
      let methodName = $('select[name="method_pay1"] option:selected').text();
      if (this.value == 1) {
        document.getElementById('id_received1').disabled = true;
        document.getElementById('id_received1').value = 0.0;
      } else if(methodName.includes("($)")){
        document.getElementById('id_received1').disabled = false;
        document.getElementById('id_received1').value = $('input[name="totalDlR"]').val();
      } else if(methodName.includes("(Bs)")){
        document.getElementById('id_received1').disabled = false;
        document.getElementById('id_received1').value = $('input[name="totalBsR"]').val();
      } else document.getElementById('id_received1').disabled = false;


      getDifference();
      updateCasheaField();
    });

    $('select[name="method_pay2"]').on('change', function () {
      let methodName = $('select[name="method_pay2"] option:selected').text();
      if (this.value == 1) {
        document.getElementById('id_received2').disabled = true;
        document.getElementById('id_received2').value = 0.0;
      } else if(methodName.includes("($)")){
        document.getElementById('id_received2').disabled = false;
        document.getElementById('id_received2').value = $('input[name="totalDlR"]').val();
      } else if(methodName.includes("(Bs)")){
        document.getElementById('id_received2').disabled = false;
        document.getElementById('id_received2').value = $('input[name="totalBsR"]').val();
      } else document.getElementById('id_received2').disabled = false;


      getDifference();
      updateCasheaField();
    });

    $('input[name="received"]').on('change keyup', function () {
      getDifference();
    }).on('keydown', function (e) {
      var keyCode= e.which;
      if (keyCode == 13){
        e.preventDefault();
        return false;
      }
    });

    $('input[name="received1"]').on('change keyup', function () {
      getDifference();
    }).on('keydown', function (e) {
      var keyCode= e.which;
      if (keyCode == 13){
        e.preventDefault();
        return false;
      }
    });

    $('input[name="received2"]').on('change keyup', function () {
      getDifference();
    }).on('keydown', function (e) {
      var keyCode= e.which;
      if (keyCode == 13){
        e.preventDefault();
        return false;
      }
    });

    $('input[name="discount"]').on('change keyup', function () {
        sales.items.discount = parseFloat(this.value);
        sales.calculate_invoice();
        getDifference();
    })
    .on('blur', function () {
        if (this.value == '') this.value = 0;
        sales.items.discount = parseFloat(this.value);
        sales.calculate_invoice();
        getDifference();
    })
    .on('keydown', function (e) {
        var keyCode= e.which;
        if (keyCode == 13){
          e.preventDefault();
          return false;
        }
    });

    document.getElementById('searchClient').style.fontSize = 'large';

    $('.select2').select2({
      theme: 'bootstrap4',
      language: 'es',
    });

    $('#datejoined').datetimepicker({
      format: 'YYYY-MM-DD',
      date: moment().format('YYYY-MM-DD'),
      locale: 'es',
      maxDate: moment().format('YYYY-MM-DD'),
    });

    $('select[name="search"]')
      .select2({
        theme: 'bootstrap4',
        language: 'es',
        ajax: {
          delay: 150,
          type: 'POST',
          url: window.location.pathname,
          data: function (params) {
            let textoBusqueda = params.term ? params.term.trim() : '';

            if(textoBusqueda === '') {
              return false; 
            }
            
            return {
              term: textoBusqueda,
              sede: sede,
              action: 'search_products',
              cashea: casheaActive() ? 1 : 0,
            };
          },
          processResults: function (data) {
            return {
              results: data,
            };
          },
        },
        placeholder: 'Búsqueda...',
        minimumInputLength: 1,
      })
      .on('select2:select', function (e) {
        let result;
        let data = e.params.data;

        if (!data.id) return false;

        data.quantity = 1;
        data.subtotal = 0.0;

        sales.items.products.forEach((element) => {
          if (element.text == data.text) {
            result = true;
          }
        });

        if (result != true) {
          sales.add(data);
          $(this).val('').trigger('change.select2');
          return false;
        } else {
          alertSweetErrorProducts('El producto ya existe en la factura');
          $(this).val('').trigger('change.select2');
          return false;
        }
    });

    $('select[name="search"]').on('select2:open', function() {
        let searchInput = $('.select2-container--bootstrap4 .select2-search__field');
        
        searchInput.off('input').on('input', function() {
            let valor = $(this).val().trim();
            
            if (valor === '') {
                $('select[name="search"]').val(null).trigger('change.select2');
                $('select[name="search"]').select2('close');
            }
        });
    });

    $('select[name="searchClient"]')
      .select2({
        theme: 'bootstrap4',
        language: 'es',
        ajax: {
          delay: 10,
          type: 'POST',
          url: window.location.pathname,
          data: function (params) {
            let queryParameters = {
              term: params.term,
              sede: sede,
              action: 'search_client',
            };
            return queryParameters;
          },
          processResults: function (data) {
            return {
              results: data,
            };
          },
        },
        placeholder: 'Búsqueda por Nombre/Cédula/RIF',
        minimunInputLength: 2,
      })
      .on('select2:select', function (e) {
        let data = e.params.data;
        $('select[name="searchClient"]').val(data.id);
        resetWorkshopVehicle();
      });
  });

  $('.formProduct').on('submit', function (e) {
    e.preventDefault();
    convertToUpperCase();
    let parameters = new FormData(this);
    submit_with_ajax(window.location.pathname, parameters, function () {
      $('#modalProduct').modal('hide');
      alertSweetSuccess('Producto registrado con éxito');
    });
  });

  $('.formCashMovement').on('submit', function (e) {
    e.preventDefault();
    convertToUpperCase();
    let parameters = new FormData(this);
    // Evita registrar el movimiento dos veces con un doble clic
    let btnSubmit = $(this).find('button[type="submit"]').prop('disabled', true);
    submit_with_ajax_with_error(
      window.location.pathname,
      parameters,
      function () {
        $('#modalCashMovement').modal('hide');
        alertSweetSuccess('Movimiento registrado con éxito');
      },
      function () {
        btnSubmit.prop('disabled', false);
      }
    );
  });

  // Send data
  $('#formSale').on('submit', function (e) {
    e.preventDefault();
    let btnSubmit = $(this).find('button[type="submit"]');
    
    convertToUpperCase();
    
    let difference = $('input[name="totalDlR"]').val();
    let check1 = document.getElementById('cash_payment').checked;
    let check2 = document.getElementById('credit_payment').checked;
    let select_cli = $('select[name="searchClient"]').val();

    if (!sales.items || !sales.items.products || activeProducts().length == 0) {
      alertSweetErrorProducts('Debe agregar al menos un producto a la venta');
      return false;
    }

    let carritovalido = true;
    activeProducts().forEach(function(prod) {
      if (parseFloat(prod.quantity) <= 0 || isNaN(parseFloat(prod.quantity))) {
        carritovalido = false;
      }
    });

    if (!carritovalido) {
      alertSweetErrorProducts('Hay productos en la tabla con cantidades inválidas o en cero.');
      return false;
    }

    if (check1 == true) {
      if (!getDifference()) {
        alertSweetErrorProducts(`Faltan ${difference}$ por pagar`);
        return false;
      }
    }

    if (select_cli == '') {
      alertSweetErrorProducts('Faltan los datos del Cliente');
      return false;
    } else if (
      check1 == true &&
      $('input[name="method_pay"]').val() == 1 &&
      $('input[name="method_pay1"]').val() == 1 &&
      $('input[name="method_pay2"]').val() == 1
    ) {
      alertSweetErrorProducts('Verifique los métodos de pago seleccionados');
      return false;
    } else if (
      check1 == true &&
      parseFloat($('input[name="received"]').val() || 0) == 0 &&
      parseFloat($('input[name="received1"]').val() || 0) == 0 &&
      parseFloat($('input[name="received2"]').val() || 0) == 0
    ) {
      alertSweetErrorProducts('Verifique los montos recibidos en los métodos de pago');
      return false;
    } else if (check1 != true && check2 != true) {
      alertSweetErrorProducts('Seleccione el Método de Pago (Contado o Crédito)');
      return false;
    }

    if (check1 == true && document.getElementById('boxCashea').style.display != 'none') {
      if (!$('#cashea_transaction_id').val().trim()) {
        alertSweetErrorProducts('Debe ingresar el ID de transacción de Cashea');
        return false;
      }
    }

    // La casilla "Venta con Cashea" y el pago con Cashea deben ir juntos
    let casheaPay = casheaPaymentSelected();
    if (casheaActive() && check2 == true) {
      alertSweetErrorProducts('Cashea solo aplica a ventas al contado');
      return false;
    }
    if (casheaActive() && !casheaPay) {
      alertSweetErrorProducts('La venta es con Cashea: seleccione Cashea como método de pago');
      return false;
    }
    if (!casheaActive() && casheaPay && check1 == true) {
      alertSweetErrorProducts('El pago es con Cashea: marque la casilla "Venta con Cashea" para aplicar el recargo a los precios');
      return false;
    }

    if (workshopRequired() && !workshopComplete()) {
      alertSweetErrorProducts('Complete el servicio de taller (vehículo y mecánico) con el botón del vehículo, junto al cliente.');
      return false;
    }

    if (check1 == true) {
      let difCalculada = parseFloat($('input[name="totalDlR"]').val() || 0);

      if (difCalculada < 0) {
        let sobrepago = Math.abs(difCalculada).toFixed(2);
        let total_factura = parseFloat(sales.items.total || 0).toFixed(2);

        alert_action(
          'Alerta de excedente',
          `Se ha detectado un excedente de ${sobrepago}$ sobre el total de la factura. ¿Confirma que desea continuar?`,
          function () {
            ejecutarEnvioVenta($('#formSale')[0], btnSubmit);
          },
          function () {
          }
        );

        return false;
      }
    }

    ejecutarEnvioVenta(this, btnSubmit);
  });

  $('#budget').on('click', function (e) {
    e.preventDefault();
    // Validations in the form
    $('input[name="type_request"]').val(1);
    let check1 = document.getElementById('cash_payment').checked;
    let check2 = document.getElementById('credit_payment').checked;
    let select_cli = $('select[name="searchClient"]').val();
    if (activeProducts().length == 0) {
      alertSweetErrorProducts('Debe agregar un producto');
      return false;
    } else if (select_cli == '') {
      alertSweetErrorProducts('Faltan los datos del Cliente');
      return false;
    } else if (!window.BUDGET_ID && check1 != true && check2 != true) {
      alertSweetErrorProducts('Seleccione el Método de Pago');
      return false;
    } else if ($('select[name="method_pay1"]').val() == '') {
      $('select[name="method_pay1"]').val(1);
    } else if ($('select[name="method_pay2"]').val() == '') {
      $('select[name="method_pay2"]').val(1);
    } else {
      // Send Data
      let form = document.getElementById('formSale');
      let parameters = new FormData(form);
      parameters.append('sales', JSON.stringify(salesPayload()));
      parameters.append('action', window.BUDGET_ID ? 'updateBudget' : 'addBudget');
      parameters.append('sede', sede);
      submit_with_ajax(
        window.location.pathname,
        parameters,
        function (response) {
          window.open(`/panel/presupuesto/pdf/${response.id}/`, '_blank');
          // Editando un presupuesto: la pantalla vuelve a una facturación nueva (sin ?budget)
          if (window.BUDGET_ID) {
            window.location.href = window.location.pathname;
            return;
          }
          window.location.reload();
          location.href = '#top';
        }
      );
    }
  });

  $('#formClient').on('submit', function (e) {
    e.preventDefault();
    convertToUpperCase();
    let parameters = new FormData(this);
    parameters.append('action', 'addClient');
    parameters.append('sede', sede);
    submit_with_ajax(window.location.pathname, parameters, function (response) {
      console.log(response);
      let option =
        '<option value="' +
        response.id +
        '">' +
        response.names +
        ' ' +
        response.ci +
        ' </option>';
      document
        .getElementById('searchClient')
        .insertAdjacentHTML('beforeend', option);

      $('select[name="searchClient"]').val(response.id);
      document.getElementById('select2-searchClient-container').innerHTML =
        response.names + ' ' + response.ci;
      $('#modalClient').modal('hide');
      alertSweetSuccess('Cliente registrado con éxito');
      resetWorkshopVehicle();
    });
  });
});

// Auxiliary functions
function optionsTypeSale() {
  if (document.getElementById('cash_payment').checked == true) {
    cash_payment();
    $('#description')
      .val('Sin observaciones').attr('placeholder', 'Agregue un comentario o nota de la venta...');
    $('select[name="method_pay"]').val(1);
  } else if (document.getElementById('credit_payment').checked == true) {
    credit_payment();
    $('#description')
      .attr('placeholder', 'Indique detalles del crédito ó presupuesto...');
  }
}

function cash_payment() {
  document.querySelectorAll('#box1,#box2,#box4').forEach(function (box) {
    box.style.display = 'block';
  });

  sales.calculate_invoice();
  getDifference();
  updateCasheaField();
}

function credit_payment() {
  $('select[name="method_pay"]').val(1);
  $('select[name="method_pay1"]').val(1);
  $('select[name="method_pay2"]').val(1);
  
  $('input[name="received"]').val('0.00');
  $('input[name="received1"]').val('0.00');
  $('input[name="received2"]').val('0.00');
  
  document.getElementById('id_received').disabled = true;
  document.getElementById('id_received1').disabled = true;
  document.getElementById('id_received2').disabled = true;

  document.querySelectorAll('#box1,#box2').forEach(function (box) {
    box.style.display = 'none';
  });

  document.querySelectorAll('#box4').forEach(function (box) {
    box.style.display = 'block';
  });

  sales.calculate_invoice();
  getDifference(); 
  updateCasheaField();
}

// Muestra/exige el ID de transacción Cashea si alguno de los 3 métodos
// seleccionados es Cashea (por id, nunca por el texto del nombre).
// ¿Alguno de los 3 métodos de pago seleccionados es Cashea?
function casheaPaymentSelected() {
  let casheaId = window.CASHEA_METHOD_ID;
  return casheaId != null && (
    $('select[name="method_pay"]').val() == casheaId ||
    $('select[name="method_pay1"]').val() == casheaId ||
    $('select[name="method_pay2"]').val() == casheaId
  );
}

function updateCasheaField() {
  let casheaId = window.CASHEA_METHOD_ID;
  let box = document.getElementById('boxCashea');
  let input = document.getElementById('cashea_transaction_id');
  if (!box || !input) return;
  let esCashea = casheaId != null && (
    $('select[name="method_pay"]').val() == casheaId ||
    $('select[name="method_pay1"]').val() == casheaId ||
    $('select[name="method_pay2"]').val() == casheaId
  );
  box.style.display = esCashea ? 'block' : 'none';
  if (!esCashea) input.value = '';
}

function selectThis(input) {
  input.select();
}

// ---- Servicio de taller ----
// Selección confirmada en el modal; se envía con el formulario mediante campos ocultos.
var workshop = { vehicleId: '', vehicleText: '', mechanics: [] };

function workshopComplete() {
  return !!workshop.vehicleId && workshop.mechanics.length > 0;
}

// La venta incluye servicio de taller cuando hay un producto de una categoría de servicio
function workshopRequired() {
  return activeProducts().some(function (p) {
    return p.category && p.category.is_workshop_service;
  });
}

// Habilita el botón del vehículo según los productos del carrito
function syncWorkshop() {
  let required = workshopRequired();
  $('#btnWorkshop').prop('disabled', !required)
    .toggleClass('btn-outline-secondary', !required)
    .toggleClass('btn-outline-info', required);
  if (!required) {
    workshop = { vehicleId: '', vehicleText: '', mechanics: [] };
  }
  renderWorkshopSummary();
}

function renderWorkshopSummary() {
  let summary = $('#workshopSummary');
  let hidden = $('#workshopHidden').empty();
  if (!workshopRequired()) {
    summary.hide().text('');
    return;
  }
  if (workshopComplete()) {
    summary
      .removeClass('text-danger').addClass('text-success').css('color', '')
      .text('Vehículo: ' + workshop.vehicleText + ' · Mecánico(s): ' + workshop.mechanics.map((m) => m.name).join(', '))
      .show();
    hidden.append($('<input type="hidden" name="workshop_vehicle">').val(workshop.vehicleId));
    workshop.mechanics.forEach(function (m) {
      hidden.append($('<input type="hidden" name="workshop_mechanics">').val(m.id));
    });
  } else {
    summary
      .removeClass('text-success text-danger').css('color', '#d9730d')
      .text('La venta incluye servicio de taller: seleccione el vehículo y el mecánico con el botón del vehículo, junto al cliente.')
      .show();
  }
}

// Al cambiar de cliente el vehículo elegido deja de ser válido (los mecánicos se conservan)
function resetWorkshopVehicle() {
  workshop.vehicleId = '';
  workshop.vehicleText = '';
  renderWorkshopSummary();
}

function loadWorkshopVehicles(selectId) {
  let clientId = $('select[name="searchClient"]').val();
  let select = $('#workshopVehicleSelect').empty();
  $('#workshopVehicleNote').text('');
  if (!clientId) return;
  let parameters = new FormData();
  parameters.append('action', 'client_vehicles');
  parameters.append('client_id', clientId);
  parameters.append('sede', sede);
  submit_with_ajax(window.location.pathname, parameters, function (rows) {
    select.empty();
    if (!rows.length) {
      $('#workshopVehicleNote').text('Este cliente no tiene vehículos asociados: use "Buscar por placa / asociar otro vehículo".');
      return;
    }
    select.append('<option value="">Seleccione un vehículo</option>');
    $.each(rows, function (i, v) {
      select.append($('<option>').val(v.id).text(v.plate + ' - ' + v.brand + ' ' + v.model));
    });
    let wanted = selectId || workshop.vehicleId || (rows.length == 1 ? rows[0].id : '');
    if (wanted) select.val(wanted);
  });
}

function vehicleParams(action) {
  let parameters = new FormData();
  parameters.append('action', action);
  parameters.append('client_id', $('select[name="searchClient"]').val());
  parameters.append('sede', sede);
  return parameters;
}

$(function () {
  $('#btnWorkshop').on('click', function () {
    if (!$('select[name="searchClient"]').val()) {
      alertSweetErrorProducts('Seleccione primero el cliente');
      return false;
    }
    $('#boxVehicleAssociate').hide();
    $('#vehicleFindNote').hide().text('');
    $('#vehicle_plate, #vehicle_brand, #vehicle_model, #vehicle_features').val('');
    $('#mechanicFilter').val('').trigger('input');
    $('.chk-mechanic').each(function () {
      $(this).prop('checked', workshop.mechanics.some((m) => m.id == this.value));
    });
    loadWorkshopVehicles();
    $('#modalWorkshop').modal('show');
  });

  $('#mechanicFilter').on('input', function () {
    let term = this.value.trim().toLowerCase();
    $('.mechanic-item').each(function () {
      $(this).toggle(!term || $(this).data('name').indexOf(term) !== -1);
    });
  });

  $('#toggleAssociate').on('click', function (e) {
    e.preventDefault();
    $('#boxVehicleAssociate').toggle();
  });

  $('#btnFindVehicle').on('click', function () {
    let parameters = vehicleParams('findvehicle');
    parameters.append('plate', $('#vehicle_plate').val());
    submit_with_ajax(window.location.pathname, parameters, function (res) {
      if (res.found) {
        $('#vehicle_brand').val(res.vehicle.brand);
        $('#vehicle_model').val(res.vehicle.model);
        $('#vehicle_features').val(res.vehicle.features);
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
    let parameters = vehicleParams('addvehicle');
    parameters.append('plate', $('#vehicle_plate').val());
    parameters.append('brand', $('#vehicle_brand').val());
    parameters.append('model', $('#vehicle_model').val());
    parameters.append('features', $('#vehicle_features').val());
    submit_with_ajax(window.location.pathname, parameters, function (res) {
      alertSweetSuccess('Vehículo asociado');
      $('#boxVehicleAssociate').hide();
      loadWorkshopVehicles(res.id);
    });
  });

  $('#btnAcceptWorkshop').on('click', function () {
    let vehicleId = $('#workshopVehicleSelect').val();
    if (!vehicleId) {
      alertSweetErrorProducts('Seleccione el vehículo al que se le hizo el servicio. Si el cliente no tiene vehículos, asócielo con "Buscar por placa / asociar otro vehículo".');
      return false;
    }
    let mechanics = [];
    $('.chk-mechanic:checked').each(function () {
      mechanics.push({ id: this.value, name: $(this).data('name') });
    });
    if (!mechanics.length) {
      alertSweetErrorProducts('Seleccione al menos un mecánico que atendió el servicio de taller');
      return false;
    }
    workshop = {
      vehicleId: vehicleId,
      vehicleText: $('#workshopVehicleSelect option:selected').text(),
      mechanics: mechanics,
    };
    renderWorkshopSummary();
    $('#modalWorkshop').modal('hide');
  });
});
