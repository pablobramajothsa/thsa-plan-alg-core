"""
Especificación de casuística por proceso Nivel 1 (hoja CalendarioFINAL del Catálogo ALG CORE V2).

Cada proceso N1 tiene una o más ACCIONES (funcionalidades). Cada acción define:
  - ev:    evidencia en la auditoría de ALG.  Formato "clase|accion|X:COD"
           (accion o comprobante "*" = cualquiera; X = C compra / V venta; prefijo* en la clase = empieza con)
  - tab:   tablas de ALG involucradas (Tablas_DB)
  - var:   variables y sus valores (salen de los maestros de ALG y del uso real 2024-2026)
           -> el generador arma los escenarios por combinación de a pares (pairwise)
  - fijos: escenarios puntuales (escenario, detalle, resultado esperado)
  - neg:   escenarios negativos / de control (escenario, detalle, resultado esperado)
  - res:   resultado esperado base de la acción
  - neg_std: claves de negativos estándar (ver NEG_STD)

Los valores de las variables se tomaron de: monedas, condiciones_compra, medios_de_pago,
tipos_negocio, comprobantes_cc_kilos, comprobantes_cv, comp_tesoreria, tipos_comp_contratos,
categorias_iva, tipos_de_ctas_ctes, plantas, rubros_articulos, impuestos_regimenes, etc.
"""

def A(nombre, ev=(), tab=(), var=None, fijos=(), neg=(), res="", neg_std=(), tipo="V"):
    return dict(nombre=nombre, ev=list(ev), tab=list(tab), var=var or {}, fijos=list(fijos),
                neg=list(neg), res=res, neg_std=list(neg_std), tipo=tipo)

# ---------------------------------------------------------------- valores reutilizables
MON = ["Pesos (P)", "Dólar divisa (D)"]
CAT_IVA = ["Responsable Inscripto", "Monotributista", "Exento", "Consumidor Final"]
CAT_IVA_PROV = ["Responsable Inscripto", "Monotributista", "Exento"]
ESPECIES = ["SOJA", "MAIZ", "TRIG", "GIRA", "CEBA"]
PLANTA = ["Planta propia (ej. 1 Carlos Casares)", "Directo (9999)", "Acondicionadora de terceros (10xx)"]
CTA_CTE = ["1 ACOPIO", "2 AGRONOMIA", "3 EXPLOTACIONES AGROP", "4 ESTACIONES DE SERVICIO", "7 FINANCIEROS"]
RUBRO_INS = ["Agroquímicos", "Semillas", "Fertilizantes"]
UM = {"Agroquímicos": "Litros", "Semillas": "Kgs / Bolsas", "Fertilizantes": "Kgs / Tn"}
AUT = ["Sin autorización (< límite)", "Con autorización N1", "Con autorización N1 y N2"]
MEDIO_PAGO_EG = ["DataNet / transferencia", "Cheque propio electrónico (E-Cheq)", "Cheque propio físico", "Cheque de terceros electrónico"]
MEDIO_PAGO_IN = ["Transferencia a cuenta bancaria", "Cheque de terceros electrónico", "Cheque de terceros físico", "Efectivo"]

EFECTOS = {
    "Dólar divisa (D)": "Toma la cotización vigente (BNA divisa) y guarda importes en moneda original y en pesos.",
    "Con autorización N1": "El comprobante queda Pendiente de autorización N1 y no avanza hasta ser aprobado.",
    "Con autorización N1 y N2": "Requiere autorización N1 y luego N2; queda trazado quién y cuándo autorizó.",
    "Actualiza costo": "Actualiza la lista de precios de costo del artículo con el precio de la operación.",
    "Financiado 30 días, tasa 5%": "Genera vencimiento a 30 días y calcula el interés de financiación.",
    "Canje (Insumos canje granos)": "Queda vinculado a un canje: la deuda se cancela con kilos de grano (aplicación en especie).",
    "Monotributista": "Emite comprobante clase C/B según corresponda y no discrimina IVA.",
    "Consumidor Final": "Emite comprobante B sin discriminar IVA.",
    "Exento": "No calcula IVA; valida la condición frente a percepciones.",
    "Cuenta y Orden": "Registra la operación por cuenta y orden del tercero (stock y liquidación al mandante).",
    "Depósito de terceros": "El stock se registra en el depósito del tercero y no en uno propio.",
    "Con corredor": "Calcula la comisión del corredor y la factura/liquidación del corredor.",
    "A fijar": "Los kilos quedan a fijar; el precio se define con fijaciones posteriores.",
    "Con retenciones": "Calcula retenciones de Ganancias/IVA/IIBB según padrón y régimen vigente.",
    "Sujeto en padrón SISA Estado 2": "Aplica las alícuotas de retención del estado SISA correspondiente.",
}

NEG_STD = {
    "obligatorios": ("Falta dato obligatorio", "Confirmar {doc} sin completar un dato obligatorio (entidad, fecha, cantidad o importe).",
                     "El sistema no permite confirmar e indica el campo faltante."),
    "permiso": ("Usuario sin permiso", "Intentar {doc} con un usuario que no tiene el rol habilitado.",
                "El sistema bloquea la acción y deja registro en la auditoría."),
    "periodo": ("Período cerrado", "Registrar {doc} con fecha de un período contable o de IVA ya cerrado.",
                "El sistema rechaza la fecha o pide autorización especial según la política de cierre."),
    "anular": ("Anulación", "Anular {doc} ya emitido.",
               "Revierte todos los efectos (stock, cuenta corriente, contabilidad, impuestos) y conserva la trazabilidad del original."),
    "anular_aplicado": ("Anulación con aplicaciones posteriores", "Intentar anular {doc} que ya tiene comprobantes posteriores aplicados.",
                        "El sistema impide la anulación o exige desaplicar primero."),
    "duplicado": ("Comprobante duplicado", "Registrar {doc} con el mismo número externo y proveedor/CUIT que uno existente.",
                  "El sistema advierte o rechaza el duplicado."),
    "credito": ("Excede límite de crédito / deuda vencida", "Emitir {doc} a un cliente que supera su línea de crédito o tiene deuda vencida.",
                "Queda bloqueado para autorización de Créditos (límite, vencido, a vencer, tasa)."),
    "stock": ("Sin stock disponible", "Emitir {doc} por una cantidad mayor al stock disponible del depósito.",
              "El sistema advierte o bloquea según la parametrización del artículo y del depósito."),
    "afip": ("Rechazo AFIP/ARCA", "Emitir {doc} electrónico y simular un rechazo o una caída del web service AFIP/ARCA.",
             "El comprobante no queda autorizado; se informa el error y se permite reintentar sin duplicar numeración."),
    "tc": ("Sin cotización cargada", "Emitir {doc} en dólares en un día sin cotización cargada.",
           "El sistema exige la cotización o toma la última vigente según la parametrización."),
}

# ====================================================================== PROCESOS N1
P = {}

# ---------------------------------------------------------------- SS.AA. Siembras Asociadas (16)
P["16.01"] = [
    A("Alta/Modificación de sociedad (contrato de socios)",
      ev=["clsSociedadDS|*|*"], tab=["sociedades", "sociedades_participaciones"],
      var={"Tipo de socio": ["Socio a resultado", "Socio aportante de campo", "Socio aportante de insumos"],
           "Participación": ["Única (100%)", "Múltiple (% por socio)"],
           "Campaña": ["Actual", "Campaña siguiente"]},
      res="Sociedad creada con sus socios y porcentajes de participación vigentes desde la fecha de inicio; disponible para imputar campos, insumos y distribución de kilos.",
      neg=[("Participaciones no suman 100%", "Cargar socios cuya participación total sea distinta de 100%.", "El sistema no permite grabar.")],
      neg_std=["obligatorios", "permiso"]),
]
P["16.02"] = [
    A("Alta/Modificación de campo y lotes THSA",
      ev=["clsCampoDS|*|*", "clsActividadCampoLoteDS|*|*"], tab=["campos", "campos_lotes", "campos_cosechas", "campos_distancias"],
      var={"Tenencia": ["Propio", "Arrendado", "Aparcería / socio"],
           "Lotes": ["Lote único", "Varios lotes con distinta actividad"],
           "Geolocalización": ["Con coordenadas y RENSPA", "Sin coordenadas"]},
      res="Campo y lotes dados de alta, con superficie, ubicación, RENSPA y distancias a plantas, disponibles para plan de siembra, cosecha y logística.",
      neg=[("Superficie de lotes mayor que la del campo", "La suma de hectáreas de los lotes supera la superficie del campo.", "El sistema advierte o bloquea.")],
      neg_std=["obligatorios"]),
]
P["16.03"] = [
    A("Liquidar arrendamiento",
      ev=["clsHistoricoCompCVDS|*|C:OA", "clsHistoricoCompCVDS|*|V:PEA"], tab=["historico_comp_campo", "historico_comp_cv", "movimientos_ctas_ctes"],
      var={"Modalidad": ["Quintales fijos de soja", "Monto fijo en USD", "Porcentaje de la cosecha"],
           "Moneda de pago": MON,
           "Forma de pago": ["Pago anticipado", "Pago a cosecha", "Pago en especie (kilos)"]},
      res="Genera la orden/factura de arrendamiento (OA / FACA), el débito en la cuenta corriente del arrendador y el costo imputado al campo y campaña.",
      neg_std=["obligatorios", "tc", "anular"]),
]
P["16.04"] = [
    A("Definir plan de siembra (actividades por campo y lote)",
      ev=["clsActividadCampoDS|*|*", "clsActividadDS|*|*"], tab=["actividades", "actividades_campos", "actividades_lotes"],
      var={"Cultivo": ["Soja 1ra", "Soja 2da", "Maíz", "Trigo", "Girasol"],
           "Rotación": ["Cultivo único", "Doble cultivo (trigo/soja 2da)"],
           "Campaña": ["Actual", "Siguiente"]},
      res="Actividad por campo y lote creada (por ejemplo S2526), con cultivo, campaña y porcentaje de incidencia, habilitada para imputar labores e insumos.",
      neg=[("Lote con dos actividades exclusivas", "Asignar dos actividades de rotación exclusiva al mismo lote y campaña.", "El sistema rechaza la superposición.")]),
]
P["16.05"] = [
    A("Elaborar presupuesto inicial por campo y cultivo",
      ev=[], tab=["cf_proyecciones", "actividades_campos"],
      var={"Nivel": ["Por campo y cultivo", "Consolidado por sociedad"],
           "Moneda": MON},
      res="Presupuesto de ingresos (rinde × precio) y costos (labores, insumos, arrendamiento, seguros) por campo y actividad, con versión inicial congelada para comparar con lo real.",
      fijos=[("Reproyección", "Modificar el rinde estimado y generar una nueva versión del presupuesto.", "Conserva la versión inicial y muestra la variación.")]),
]
P["16.06"] = [
    A("Definir estrategia de cobertura de seguros",
      ev=[], tab=["historico_comp_campo"],
      var={"Riesgo": ["Granizo", "Multirriesgo"], "Cultivo": ["Soja", "Maíz", "Trigo"]},
      res="Cobertura definida por campo, lote y cultivo, con suma asegurada y prima estimada que alimenta el presupuesto."),
]
P["16.07"] = [
    A("Liquidar seguros",
      ev=[], tab=["historico_comp_campo", "comprobantes_campos"],
      var={"Prorrateo": ["Un campo", "Varios campos o socios"], "Moneda": MON},
      res="Factura de seguros (FACT) registrada y prorrateada a campos, actividades y socios según la participación.",
      neg_std=["duplicado", "periodo"]),
]
P["16.08"] = [
    A("Planificar y ejecutar labores (orden de trabajo)",
      ev=["clsHistCCampoDS|*|*", "clsHistoricoCompCVDS|*|C:OT", "clsHistoricoCompCVDS|*|V:PEL"],
      tab=["historico_comp_campo", "historico_comp_campo_detalles", "historico_comp_campo_articulos", "historico_comp_campo_participa"],
      var={"Labor": ["Siembra", "Pulverización", "Fertilización", "Cosecha"],
           "Contratista": ["Contratista tercero", "Equipo propio THSA"],
           "Insumos": ["Con insumos de stock THSA", "Insumos aportados por socio (AIE)", "Sin insumos"]},
      res="Orden de trabajo (OT) emitida por campo y lote, con hectáreas, tarifa e insumos; consume stock del depósito de producción e imputa el costo a la actividad y a los socios.",
      fijos=[("Ajuste de OT", "Emitir una OT de ajuste (OTN) por diferencia de hectáreas realizadas.", "Ajusta costo e insumos sin anular la OT original.")],
      neg_std=["obligatorios", "stock", "anular"]),
    A("Pase de insumos entre campos o campañas",
      ev=["clsHistCCampoDS|*|*"], tab=["historico_comp_campo", "comprobantes_campos"],
      var={"Tipo de pase": ["Entre campos misma campaña (SALE/ENTRA)", "Cambio de campaña (SALECA/ENTCAM)"]},
      res="Genera salida del origen y entrada en el destino por la misma cantidad y valor; en el cambio de campaña se emiten la factura y la NC internas (FACCAM/NCRCAM)."),
]
P["16.08"].append(
    A("Facturación interna de insumos a explotaciones propias",
      ev=["clsHistoricoCompCVDS|*|V:FI", "clsHistoricoCompCVDS|*|V:NI", "clsHistoricoCompCVDS|*|V:FICAM", "clsHistoricoCompCVDS|*|V:NICAM",
          "clsHistoricoCompCVDS|*|V:FIRES", "clsHistoricoCompCVDS|*|V:NCIRES", "clsHistoricoCompCVDS|*|V:PEIRES", "clsHistoricoCompCVDS|*|V:ENTCA2", "clsHistoricoCompCVDS|*|V:SALEC2"],
      tab=["historico_comp_cv", "historico_comp_campo"],
      var={"Comprobante": ["Factura interna explotaciones (FI)", "NC interna explotaciones (NI)", "Reserva de insumos propios (PEIRES/FIRES)", "Cambio de campaña (FICAM/NICAM)"],
           "Valorización": ["A costo", "A precio de lista interna"]},
      res="Transferencia de insumos del negocio Insumos a las explotaciones de SS.AA., con costo imputado a la actividad y resultado interno eliminado en el consolidado."))

P["16.09"] = [
    A("Cierre parcial de inversión (10/3)",
      ev=[], tab=["historico_comp_campo", "asientos"],
      var={"Alcance": ["Por campo", "Por sociedad"]},
      res="Corte de la inversión acumulada por campo y actividad a la fecha de corte, con reporte por socio y saldos comparables con contabilidad."),
]
P["16.10"] = [
    A("Estimación de cierre de gestión por campo y cultivo",
      ev=[], tab=["historico_comp_campo", "actividades_campos"],
      var={"Cultivo": ["Gruesa (soja/maíz)", "Fina (trigo/cebada)"]},
      res="Margen estimado por campo y cultivo (ingreso estimado − costos reales y comprometidos)."),
]
P["16.11"] = [
    A("Liquidar labores y cosecha a contratistas",
      ev=["clsHistCCampoDS|*|*", "clsHistoricoCompCVDS|*|C:FAD"], tab=["historico_comp_campo", "historico_comp_cv"],
      var={"Comprobante": ["Factura del contratista contra OT", "Factura otros gastos de campo (FOGC)"],
           "Pago": ["En pesos", "En especie (kilos)"]},
      res="Factura del contratista registrada contra las OT (control de hectáreas y tarifa); genera la deuda en cuenta corriente y el costo real por actividad.",
      neg=[("Factura mayor a la OT", "Registrar una factura cuyo importe o hectáreas superan lo de la OT.", "Advierte la diferencia y pide autorización.")],
      neg_std=["duplicado", "periodo"]),
]
P["16.12"] = [
    A("Registrar cosecha (ingreso de kilos por campo)",
      ev=["clsDistribucionCampoDS|*|*", "clsIngresoPlantaDS|Alta|*"], tab=["planillas_cosecha", "planillas_cosecha_mov", "ingresos_plantas", "movimientos_cc_kilos"],
      var={"Destino de la cosecha": ["Planta propia", "Silo bolsa en campo", "Directo a puerto/fábrica"],
           "Especie": ESPECIES[:3]},
      res="Los kilos cosechados se registran por campo, lote y actividad, y quedan en la cuenta corriente de kilos de la sociedad para distribuir a los socios.",
      fijos=[("Cosecha en silo bolsa", "Registrar los kilos en silo bolsa (silo_campo) y luego su extracción.", "El stock en silo se controla hasta el traslado a planta.")]),
]
P["16.13"] = [
    A("Cierre y distribución de kilos entre socios (31/5)",
      ev=["clsDistribucionCampoDS|*|*", "clsMovimientosCCKilosDS|*|*"], tab=["pasaje_kilos_productores", "movimientos_cc_kilos", "sociedades_participaciones"],
      var={"Distribución": ["Según participación", "Con ajuste manual"], "Especie": ESPECIES[:2]},
      res="Kilos distribuidos a la cuenta corriente de kilos de cada socio (PA/PD) según su participación; la suma distribuida es igual a la producción.",
      neg=[("Distribución mayor que lo producido", "Distribuir más kilos de los disponibles de la sociedad.", "El sistema bloquea.")]),
]
P["16.14"] = [
    A("Cierre de gestión por campo y cultivo (31/7)",
      ev=[], tab=["historico_comp_campo", "asientos", "actividades_campos"],
      var={"Alcance": ["Campo", "Sociedad", "Consolidado THSA"]},
      res="Resultado definitivo por campo y cultivo; costos y producción congelados para la campaña y conciliados con contabilidad (18.05)."),
]
P["16.15"] = [
    A("Informes de gestión (AAPRESID, CREA, Huella de carbono, EPA)",
      ev=[], tab=["actividades_campos", "historico_comp_campo_articulos"],
      var={"Informe": ["AAPRESID", "CREA", "Huella de carbono", "EPA"]},
      res="Informe exportable con superficie, rindes, insumos aplicados (principio activo y dosis) y labores por lote."),
]

# ---------------------------------------------------------------- Granos - Compra al Pago (2)
P["2.01"] = [
    A("Alta de confirmación de venta (compra primaria) con condiciones",
      ev=["clsConfirmacionVentaDS|Alta|*", "clsConfirmacionVentaDS|AnularConfirmacionVenta|*", "clsConfirmacionVentaDS|DeleteByNumber|*", "clsParametroGastoABCDS|*|*", "clsGastoSecadoDS|*|*"],
      tab=["cabecera_cc_kilos", "movimientos_cc_kilos", "parametros_gastos_abc", "comprobantes_cc_kilos", "tipos_negocio"],
      var={"Tipo de venta": ["Venta a Fijar (AF)", "Venta por Mercado / Pizarra (VM)", "Venta Forward (VF)", "Venta Anticipada (VA)",
                             "Venta por Mercado en dólares (VD)", "A fijar por Insumos (AI)", "Venta Fw por Insumos (VX)", "Fw c/retiro cheque diferido (VQ/AQ)"],
           "Especie": ESPECIES,
           "Moneda": MON,
           "Condición de pago": ["7 días corridos", "5 días hábiles c/entrega", "Fecha cierta c/entrega", "Canje por insumos y/o servicios"],
           "Gastos comerciales": ["Gastos ABC estándar", "Gastos ABC especiales del productor"]},
      res="Confirmación de venta registrada en la cuenta corriente de kilos del productor (salida), con precio o fórmula, condición de pago y gastos comerciales (comisión, secada, zarandeo, flete) aplicables.",
      neg=[("Kilos mayores que el disponible", "Confirmar una venta por más kilos que el saldo disponible del productor.", "El sistema advierte o bloquea según la política comercial."),
           ("Productor sin documentación", "Confirmar una venta a un productor con documentación vencida o pendiente.", "Bloquea o pide autorización.")],
      neg_std=["obligatorios", "permiso", "anular"]),
    A("Pesificación y fijación de precio",
      ev=["clsConfirmacionVentaDS|SaveFijaciones|*"], tab=["movimientos_cc_kilos", "mercados", "mercados_pizarras", "monedas_cotizaciones"],
      var={"Fijación": ["Fijación total", "Fijación parcial (varias)"],
           "Referencia de precio": ["Pizarra Cámara Rosario", "Precio pactado", "Mercado a término (MAT)"],
           "Pesificación": ["Tipo de cambio BNA del día", "Tipo de cambio fijado en contrato"]},
      res="Fijaciones registradas con fecha, kilos y precio; los kilos fijados quedan disponibles para liquidar (1116B/C) y el saldo sigue a fijar.",
      neg=[("Fijar más kilos que los confirmados", "Registrar fijaciones que superan los kilos de la confirmación.", "El sistema bloquea.")]),
    A("Campos y distancias para el flete",
      ev=["clsPlantaDS|Modifica Distancias|*", "clsProductorDS|Modifica Lugares de Descarga|*"], tab=["campos", "campos_distancias", "plantas"],
      var={"Origen": ["Campo nuevo", "Campo existente"], "Destino": ["Planta propia", "Puerto"]},
      res="Distancia campo-planta cargada; se usa para calcular la tarifa de flete (CATAC) y el gasto de flete de la confirmación."),
]
P["2.02"] = [
    A("Autorizar confirmación de venta, condiciones, pesificación y fijación",
      ev=["clsConfirmacionVentaDS|Modif|*", "clsParametroGastoABCDS|Modifica Limites|*", "clsParametroGastoABCDS|Copiar Limites|*"],
      tab=["movimientos_cc_kilos", "parametros_gastos_abc", "grupos_tareas"],
      var={"Situación": ["Precio dentro del límite", "Precio fuera del límite (requiere Mesa)", "Gasto especial distinto del estándar"],
           "Asociación": ["Asociar condición a la confirmación", "Sin condición especial"]},
      res="La Mesa Comercial autoriza o rechaza; queda registrado quién autorizó y la confirmación se habilita para liquidar.",
      fijos=[("Rechazo", "La Mesa rechaza la confirmación por precio.", "La confirmación vuelve al comercial con el motivo y no se puede liquidar.")],
      neg_std=["permiso"]),
]
P["2.03"] = [
    A("Autorizar pedido de insumos con condición canje",
      ev=["clsHistoricoCompCVDS|AutorizarComprobante|V:PED", "clsHistoricoTesoreriaDS|Emitir|TCC"],
      tab=["historico_comp_cv", "canjes", "relacion_canjes", "condiciones_compra"],
      var={"Canje": ["Canje a cosecha (precio fijado)", "Canje a fijar", "Pago en especie (disponible)"],
           "Especie": ESPECIES[:3],
           "Relación de canje": ["Relación estándar", "Relación especial autorizada"]},
      res="El pedido (PED) con condición 'Insumos canje granos' queda autorizado; la deuda de insumos queda vinculada a kilos comprometidos y se cancela con la aplicación en especie (TCC).",
      neg=[("Kilos comprometidos insuficientes", "Autorizar un canje cuyo equivalente en kilos supera la producción estimada o disponible.", "Queda bloqueado para Créditos.")],
      neg_std=["permiso", "credito"]),
]
P["2.04"] = [
    A("Contrato de compra secundaria (alta)",
      ev=["clsContratoDS|Alta|*", "clsContratoDS|Modif|*"], tab=["comprobantes_contratos", "tipos_negocio", "camaras_arbitrales"],
      var={"Tipo de negocio": ["Disponible contra entrega (CME)", "A fijar (AFI)", "Futuro precio hecho (AFC)", "Canje (CAN)"],
           "Contraparte": ["Con corredor", "Directo"],
           "Moneda": MON,
           "Especie": ESPECIES[:3]},
      res="Contrato de compra registrado con kilos, precio o fórmula, plazos de entrega, corredor y cámara; queda disponible para aplicar cartas de porte o tickets.",
      neg_std=["obligatorios", "anular"]),
]
P["2.05"] = [
    A("Contrato de compra secundaria - gestión de Mesa (fijaciones y modificaciones)",
      ev=["clsContratoDS|Modifica Fijaciones|*", "clsMercadoDS|*|*"], tab=["comprobantes_contratos", "mercados", "mat_operaciones"],
      var={"Operación": ["Fijación", "Prórroga de entrega", "Cambio de destino"],
           "Cobertura": ["Sin cobertura", "Con cobertura MAT"]},
      res="Las modificaciones quedan versionadas y trazadas; las fijaciones actualizan los kilos a liquidar del contrato.",
      neg_std=["permiso"]),
]
P["2.06"] = [
    A("Registrar factura / liquidación de contratos de compra",
      ev=["clsComprobanteContratoDS|*|*"], tab=["comprobantes_contratos", "comprobantes_contratos_detalle", "comprobantes_contratos_impuest", "tipos_comp_contratos"],
      var={"Comprobante": ["Liquidación parcial electrónica (LP)", "Liquidación definitiva electrónica (LD)", "Factura parcial directa (FC)",
                           "Factura final directa (FF)", "Liquidación 1116B de corredor (LB/LF)", "Ajuste liquidación definitiva (AJ)", "Nota de débito corredor (DC)"],
           "Contraparte": ["Con corredor", "Directo"],
           "Retenciones": ["Con retenciones", "Sin retención (exento / certificado)"]},
      res="Comprobante registrado contra el contrato y la orden; genera crédito en la cuenta corriente del vendedor, libro IVA compras, retenciones y asiento contable.",
      neg_std=["duplicado", "periodo", "anular"]),
]
P["2.07"] = [
    A("Entrega de granos - pedido de cupo y orden de carga",
      ev=["clsPedidoCuposDS|*|*", "clsLogisticaTransporteDS|*|*", "clsContratoDS|ReservarCuposContratoVenta|*", "clsContratoDS|CancelarCuposContratoVenta|*"],
      tab=["pedidos_cupos", "pedidos_cupos_camiones", "pedidos_flete", "pedidos_flete_camiones", "turnos_camiones"],
      var={"Movimiento": ["Retiro de campo (R)", "Entrega a contrato (C)", "Movimiento interno (N)"],
           "Contratación del flete": ["Flete por THSA (S)", "Flete del productor (P)", "Flete de tercero (T)"],
           "Transporte": ["Camión", "Vagón"]},
      res="Pedido de cupo y orden de carga emitidos con camión, chofer y destino; el cupo queda reservado contra el contrato de venta.",
      fijos=[("Anular orden y re-pedir", "Anular una orden de carga y crear un nuevo pedido.", "Libera el cupo y conserva el historial."),
             ("Cancelar cupos de contrato", "Cancelar cupos no usados de un contrato de venta.", "Los cupos vuelven a quedar disponibles.")],
      neg=[("Cupo vencido", "Usar un cupo con fecha vencida.", "El sistema bloquea y pide un nuevo cupo.")]),
]
P["2.08"] = [
    A("Registrar descargas (carta de porte electrónica)",
      ev=["clsCartaDePorteDS|*|*", "clsInterfazEntregadoresDS|*|*"], tab=["cartas_de_porte", "interfaz_entregadores", "analisis_cp", "analisis_cp_detalle"],
      var={"Origen de la descarga": ["Interfaz del entregador", "Carga manual"],
           "Estado de la CPE": ["Autorizada", "En error", "Con diferencia de kilos"],
           "Destino": ["Puerto", "Fábrica", "Planta propia"]},
      res="Descarga informada con kilos descargados, mermas y calidad; la carta de porte queda lista para aplicar al contrato.",
      neg=[("CPE inexistente", "Informar la descarga de una CPE que no existe o no está autorizada en AFIP.", "Se rechaza y queda en la bandeja de errores.")]),
]
P["2.09"] = [
    A("Control AFIP (CPE, COT, WSLPG)",
      ev=["clsHistoricoCompCVDS|UpdateCOT|*", "clsInterfazEntregadoresDS|Alta|*"], tab=["interfaz_entregadores", "cartas_de_porte", "historico_1116a"],
      var={"Control": ["CPE autorizada vs descargada", "COT (ARBA) del remito", "Liquidación electrónica WSLPG"],
           "Resultado": ["Coincide", "Con diferencia"]},
      res="Conciliación entre lo registrado y lo informado a AFIP/ARCA y ARBA; las diferencias quedan listadas para corregir.",
      neg_std=["afip"]),
]
P["2.10"] = [
    A("Aplicación de tickets / cartas de porte a contratos y confirmaciones",
      ev=["clsConfirmacionVentaDS|AplicarEntregasRetiros|*", "clsAplicacionDS|PasarKilos|*", "clsConfirmacionVentaDS|PasarKilos|*", "clsTicketDS|*|*"],
      tab=["aplicaciones", "aplicaciones_entregas", "aplicaciones_hist", "tickets", "movimientos_cc_kilos"],
      var={"Aplicación": ["Ticket de planta a confirmación de venta", "Carta de porte a contrato de compra", "Carta de porte a contrato de venta"],
           "Kilos": ["Aplicación total", "Aplicación parcial", "Pasar kilos a otro contrato"]},
      res="Kilos aplicados al contrato o confirmación; el saldo pendiente de entrega se actualiza y los kilos quedan habilitados para certificar o liquidar.",
      neg=[("Sobreaplicación", "Aplicar más kilos que el saldo del contrato.", "El sistema bloquea según la validación de sobreaplicación del tipo de negocio.")]),
]
P["2.11"] = [
    A("Registración de calidad (análisis de cartas de porte)",
      ev=["clsAnalisisCPDS|*|*", "clsEstandarDS|*|*"], tab=["analisis_cp", "analisis_cp_detalle", "rubros_analisis", "tabla_humedad"],
      var={"Resultado del análisis": ["Dentro de estándar", "Con rebaja (fuera de estándar)", "Rechazo / grado fuera de base"],
           "Especie": ESPECIES[:4]},
      res="Análisis registrado por rubro; calcula mermas (humedad, zarandeo, volátil), bonificaciones o rebajas y factor/grado que impactan en la liquidación."),
]
P["2.12"] = [
    A("Registración de calidad en plantas",
      ev=["clsAnalisisDS|*|*"], tab=["analisis", "analisis_detalle", "ingresos_plantas_analisis"],
      var={"Momento": ["Calada al ingreso", "Análisis pendiente posterior"], "Laboratorio": ["Propio", "Cámara arbitral"]},
      res="Análisis asociado al ticket de ingreso; actualiza mermas y factor y queda disponible para certificar (1116A)."),
]
P["2.13"] = [
    A("Facturación de servicios de acopio",
      ev=["clsHistoricoCompCVDS|Emitir|V:FASCER", "clsHistoricoCompCVDS|Emitir|V:FACPE", "clsHistoricoCompCVDS|Emitir|V:FACINT", "clsHistoricoCompCVDS|Emitir|V:NCACER", "clsHistoricoCompCVDS|*|V:FCAJ", "clsHistoricoCompCVDS|*|V:NCRAJ"],
      tab=["historico_comp_cv", "historico_comp_cv_articulos", "historico_aco_servicios"],
      var={"Comprobante": ["Factura servicios de cereales (FASCER)", "Factura pago en especie (FACPE)", "Factura interna gasto cero (FACINT)", "NC anulación servicios (NCACER)"],
           "Servicio": ["Secada", "Zarandeo", "Almacenaje", "Fumigación"],
           "Cliente": CAT_IVA[:3]},
      res="Factura electrónica con CAE por los servicios de planta; débito en la cuenta corriente de acopio y kilos cobrados por servicios (KS) cuando se paga en especie.",
      neg_std=["afip", "anular"]),
]
P["2.14"] = [
    A("Certificación de calidad (1116A / 1116RT)",
      ev=["Certificados#A (Emisión)*", "Certificados#A (Anulación)*", "clsHistorico1116ADS|*|*", "clsHistorico1116RTDS|*|*"],
      tab=["historico_1116a", "historico_1116a_analisis", "historico_1116rt", "imputacion_1116"],
      var={"Certificado": ["1116A depósito", "1116RT retiro/transferencia"],
           "Emisión": ["Electrónica WSLPG", "Manual"]},
      res="Certificado emitido y autorizado en AFIP (WSLPG) con kilos, calidad y planta; queda disponible para liquidar.",
      neg_std=["afip", "anular"]),
]
P["2.15"] = [
    A("Liquidación de granos al productor (1116B/C)",
      ev=["Liquidacion#BC (Emisión)*", "Liquidacion#BC (Anulación)*", "clsHistorico1116BCDS|*|*"],
      tab=["historico_1116bc", "historico_1116bc_deducciones", "historico_1116bc_parciales", "retenciones_percepciones"],
      var={"Tipo": ["1116C (con certificado)", "1116B (con corredor)"],
           "Liquidación": ["Total", "Parcial / anticipo", "Final con ajuste"],
           "Condición IVA del productor": ["Responsable Inscripto", "Monotributista", "Exento"],
           "Retenciones": ["Con retenciones", "Sujeto en padrón SISA Estado 2"],
           "Moneda": MON},
      res="Liquidación electrónica (COE) con precio, deducciones (comisión, secada, flete, sellado) y retenciones; crédito al productor en cuenta corriente, libro IVA y asiento.",
      neg_std=["afip", "anular", "periodo"]),
]
P["2.16"] = [
    A("Sellado de liquidaciones",
      ev=[], tab=["historico_1116bc", "retenciones_percepciones", "impuestos_regimenes"],
      var={"Provincia": ["Buenos Aires", "Otra provincia"], "Situación": ["Alcanzado", "Exento"]},
      res="Calcula el sellado y el derecho de registro (régimen 11001/11002) sobre la liquidación y lo descuenta al productor."),
]
P["2.17"] = [
    A("Pago y aplicación al productor",
      ev=["clsHistoricoTesoreriaDS|*|OP", "clsHistoricoTesoreriaDS|*|PVP", "clsHistoricoTesoreriaDS|*|TCC", "clsHistoricoTesoreriaDS|*|TCCPE", "clsHistoricoTesoreriaDS|*|TCD", "clsConfirmacionVentaDS|SaveAplicacionesCtaCtes|*"],
      tab=["historico_c_tesoreria", "historico_c_tesoreria_pagos", "historico_c_tesoreria_cta_cte", "movimientos_ctas_ctes"],
      var={"Comprobante": ["Previsión de pago (PVP)", "Orden de pago (OP)", "Aplicación de pago en especie (TCC)", "Aplicación en U$D (TCD)"],
           "Medio de pago": MEDIO_PAGO_EG,
           "Saldo": ["Pago total", "Pago parcial", "Compensa deuda de insumos y paga el neto"]},
      res="Pago emitido o aplicación registrada; cancela la liquidación en la cuenta corriente, genera el movimiento de fondos y el asiento.",
      neg_std=["anular_aplicado", "permiso"]),
]

# ---------------------------------------------------------------- Logística (3)
P["3.01"] = [
    A("Movimiento de mercadería (pedidos de flete y órdenes de carga)",
      ev=["clsLogisticaTransporteDS|*|*"], tab=["pedidos_flete", "pedidos_flete_camiones", "vueltas_logistica", "puntos_logisticos"],
      var={"Tipo": ["Retiro de campo", "Entrega a contrato", "Transferencia entre plantas"],
           "Estado": ["No iniciado", "Iniciado", "Finalizado"],
           "Cobra flete": ["Sí", "No"]},
      res="Pedido de flete con camiones asignados, seguimiento de estado y vínculo con el contrato o la confirmación de venta.",
      neg=[("Camión duplicado", "Asignar el mismo camión a dos órdenes simultáneas.", "El sistema advierte.")]),
]
P["3.02"] = [
    A("Contratación de transporte (condiciones y tarifas de flete)",
      ev=["clsCondicionesFleteDS|*|*", "clsTarifaFleteDS|*|*", "clsTarifaFleteVigenciaDS|*|*", "clsCondicionFleteCVDS|*|*"],
      tab=["condiciones_flete", "tarifas_fletes", "valores_tarifas_fletes", "condiciones_flete_cv"],
      var={"Tarifa": ["Tarifa CATAC por km", "Tarifa fija por viaje", "Tarifa en USD"],
           "Origen": ["Campo productor", "Planta"],
           "Empresa": ["Empresa de transporte", "Transportista individual"]},
      res="Condición de flete vigente por especie, cosecha, origen y destino, con tarifa y fechas; se usa para valorizar los viajes.",
      fijos=[("Nueva vigencia por porcentaje", "Generar una nueva tarifa con un porcentaje de aumento sobre la base.", "Crea la nueva vigencia sin modificar los viajes anteriores.")]),
]
P["3.03"] = [
    A("Liquidación de fletes a transportistas",
      ev=["clsHistoricoCompCVDS|*|C:PREFLE", "clsHistoricoCompCVDS|*|C:FACFLE", "clsHistoricoCompCVDS|*|C:AJPRE", "clsViajeTransportistaDS|*|*"],
      tab=["historico_comp_cv", "cartas_de_porte", "comprobante_ajuste_viajes"],
      var={"Comprobante": ["Preliquidación de flete (PREFLE)", "Factura de flete (FACFLE)", "Ajuste de preliquidación (AJPRE)", "NC / ND flete"],
           "Viaje": ["Carta de porte", "Ticket de salida", "Remito de insumos"],
           "Moneda": MON},
      res="Preliquidación por viajes (kilos × tarifa) y factura del transportista contra la preliquidación; deuda en cuenta corriente y retenciones de fletes (Ganancias 95, IIBB 62).",
      neg=[("Viaje ya liquidado", "Incluir un viaje que ya fue preliquidado.", "El sistema lo excluye o bloquea.")],
      neg_std=["duplicado", "anular"]),
    A("Facturación de fletes a productores",
      ev=["clsHistoricoCompCVDS|Emitir|V:FACF", "clsHistoricoCompCVDS|*|V:FACT", "clsHistoricoCompCVDS|*|V:FCFESP", "clsHistoricoCompCVDS|*|V:NCFESP", "clsViajeTransportistaDS|ActualizaFacturaEmision|*"], tab=["historico_comp_cv"],
      var={"Tipo": ["Flete a productor (FACF)", "Flete a transportista (FACT)", "Flete especial (FCFESP)"]},
      res="Factura de flete al productor con CAE; débito en la cuenta corriente y los viajes marcados como facturados.",
      neg_std=["afip"]),
]

# ---------------------------------------------------------------- Granos - Stock (4)
P["4.01"] = [
    A("Ingreso de camión a planta (ticket de entrada)",
      ev=["clsIngresoPlantaDS|*|*"], tab=["ingresos_plantas", "ingresos_plantas_analisis", "tickets", "tickets_historico"],
      var={"Tipo de ingreso": ["Entrada de productor (E)", "Entrada por contrato (C)", "Retiro / devolución (R)", "Producción propia (P)", "Transferencia (T)"],
           "Pesaje": ["Balanza automática (A)", "Manual (M)"],
           "Especie": ESPECIES},
      res="Ticket de entrada con bruto, tara, neto, calada y mermas; suma kilos a la cuenta corriente del productor (TK) y al stock de la planta.",
      fijos=[("Baja de ingreso", "Dar de baja un ingreso con CP y ticket asociados.", "Revierte stock y cuenta corriente de kilos y deja la trazabilidad.")],
      neg=[("Camión sin turno o CPE", "Registrar el ingreso de un camión sin carta de porte válida.", "El sistema bloquea o pide autorización.")]),
    A("Egreso de planta (ticket de salida / carta de porte)",
      ev=["clsEgresoPlantaDS|*|*"], tab=["movimientos_plantas", "cartas_de_porte", "tickets"],
      var={"Destino": ["Contrato de venta", "Transferencia a otra planta", "Retiro del productor"],
           "Documento": ["CPE automotor", "CPE ferroviaria"]},
      res="Egreso con ticket de salida y CPE emitida; descuenta stock de la planta y, si es retiro, de la cuenta corriente del productor.",
      neg_std=["stock", "afip"]),
]
P["4.02"] = [
    A("Gestión de stock de granos en planta",
      ev=["clsMovimientoPlantaDS|*|*", "clsMovimientosCCKilosDS|*|*", "clsDetalleDispKilosDS|*|*"],
      tab=["movimientos_plantas", "movimientos_cc_kilos", "cabecera_plantas", "cabecera_disp_kilos", "reportes_stock"],
      var={"Movimiento": ["Diferencia de descarga (DD)", "Transferencia entre plantas (TA/TD)", "Merma (DM)", "Pase de cosecha (PS/PE)", "Elaboración (EE/ES)"],
           "Tipo de stock": ["Acopio (ACO)", "Acondicionamiento (CND)"]},
      res="Movimiento de stock registrado; el stock físico de la planta concilia con la suma de las cuentas corrientes de kilos más el stock propio.",
      fijos=[("Conciliación de stock", "Comparar el stock de la planta con el saldo de las cuentas corrientes de kilos por especie y cosecha.", "Reporte de diferencias en cero o justificadas.")]),
]

# ---------------------------------------------------------------- Granos - Venta (5)
DERIVADOS = A("Negocios de derivados granarios (compra y venta)",
      ev=["clsHistoricoCompCVDS|*|C:OCDG", "clsHistoricoCompCVDS|*|V:PEDDG", "clsHistoricoCompCVDS|*|V:REMDG1", "clsHistoricoCompCVDS|*|C:REMDG1",
          "clsHistoricoCompCVDS|*|C:NCDER", "clsHistoricoCompCVDS|*|C:NDDER", "clsHistoricoCompCVDS|*|C:FCDER", "clsHistoricoCompCVDS|*|V:NDDERI",
          "clsHistoricoCompCVDS|*|V:NCDERI", "clsHistoricoCompCVDS|*|V:NDDER", "clsHistoricoCompCVDS|*|V:NCDER"],
      tab=["historico_comp_cv", "tipos_de_ctas_ctes"],
      var={"Operación": ["OC de derivados (OCDG)", "Pedido de derivados (PEDDG)", "Remito de derivado granario (REMDG1)", "ND/NC de derivados"],
           "Moneda": MON},
      res="Operación de derivados (harina, pellet, aceite) con cuenta corriente 9 DERIVADOS, stock y facturación propia.")

P["5.01"] = [
    A("Registrar contrato de venta",
      ev=["clsContratoDS|Alta|*", "clsContratoDS|Modif|*", "clsContratoDS|ReservarCuposContratoVenta|*"],
      tab=["comprobantes_contratos", "tipos_negocio", "mat_operaciones", "camaras_arbitrales"],
      var={"Tipo de negocio": ["Disponible contra entrega (CME)", "A fijar (AFI)", "Forward (FW)", "FOB exportación", "A depósito (DEP)"],
           "Contraparte": ["Con corredor", "Directo exportador"],
           "Moneda": MON,
           "Especie": ESPECIES[:4]},
      res="Contrato de venta con kilos, precio o fórmula, destino, plazos, corredor y cámara; habilita reservar cupos y aplicar descargas.",
      neg_std=["obligatorios", "anular"]),
]
P["5.02"] = [
    A("Emitir o registrar factura / liquidación de contratos de venta",
      ev=["clsComprobanteContratoDS|*|*", "clsLiquidacionFinalDS|*|*"],
      tab=["comprobantes_contratos", "comprobantes_contratos_detalle", "liquidaciones_finales", "liquidaciones_finales_detalle"],
      var={"Comprobante": ["Liquidación parcial corredor (LP)", "Liquidación definitiva electrónica (LD)", "Factura parcial directa (FC)",
                           "Factura final directa (FF)", "ND/NC recibidas del comprador (DD/CD)", "NC corredor (CC)", "Factura de exportación (FE)"],
           "Contraparte": ["Con corredor", "Directo"],
           "Moneda": MON},
      res="Comprobante asociado a contrato y orden; débito en la cuenta corriente del comprador, libro IVA ventas, retenciones sufridas y asiento.",
      neg_std=["duplicado", "afip", "anular", "periodo"]),
]
P["5.03"] = [
    A("Cobro por venta de granos",
      ev=["clsHistoricoTesoreriaDS|*|RI", "clsHistoricoTesoreriaDS|*|RR", "clsHistoricoTesoreriaDS|*|APC"],
      tab=["historico_c_tesoreria", "historico_c_tesoreria_pagos", "historico_c_tesoreria_retenc", "retenciones_percepciones"],
      var={"Comprobante": ["Recibo de ingreso (RI)", "Recibo de retenciones (RR)", "Aplicación misma cuenta corriente (APC)"],
           "Medio": MEDIO_PAGO_IN[:2],
           "Retenciones sufridas": ["Con retenciones (Ganancias/IVA/IIBB)", "Sin retenciones"]},
      res="Cobro registrado y aplicado a las liquidaciones; certificados de retención sufrida cargados para la posición fiscal.",
      neg_std=["anular_aplicado"]),
]

# ---------------------------------------------------------------- Insumos - Compra (6)
P["6.01"] = [
    A("Emitir orden de compra de insumos",
      ev=["clsHistoricoCompCVDS|*|C:OC", "clsHistoricoCompCVDS|*|C:OCC", "clsHistoricoCompCVDS|*|C:OCSC", "clsHistoricoCompCVDS|*|C:ANUOC"],
      tab=["historico_comp_cv", "historico_comp_cv_articulos", "articulos", "articulos_precios", "lista_precios"],
      var={"Moneda": MON,
           "Condición de compra": ["Contado", "Financiado 30 días, tasa 5%", "Canje (Insumos canje granos)", "Consignación"],
           "Rubro": RUBRO_INS,
           "Circuito": ["Circuito comercial (CC)", "Circuito logístico (CL)"],
           "Depósito": ["Depósito propio", "Depósito de terceros"],
           "Tipo de operación": ["Compra", "Cuenta y Orden"],
           "Autorización": AUT,
           "Lista de precio": ["Actualiza costo", "No actualiza costo"],
           "Lugar de entrega": ["Depósito THSA", "Campo del productor"]},
      res="Orden de compra emitida con proveedor, artículos, unidad, precio, condición, lugar y fecha de entrega; queda pendiente de recibir y facturar.",
      neg=[("OC sobre artículo inactivo", "Emitir una OC con un artículo dado de baja.", "El sistema no lo permite.")],
      neg_std=["obligatorios", "permiso", "anular_aplicado"]),
]
P["6.02"] = [
    A("Registrar factura de compra de insumos",
      ev=["clsHistoricoCompCVDS|*|C:FAC", "clsHistoricoCompCVDS|*|C:FAGACI", "clsHistoricoCompCVDS|*|C:NCR", "clsHistoricoCompCVDS|*|C:NDE"],
      tab=["historico_comp_cv", "libros_iva", "libros_iva_alicuotas", "movimientos_ctas_ctes"],
      var={"Comprobante": ["Factura insumos contra remito/OC (FAC)", "FAG acopio/insumos (FAGACI)", "Nota de crédito (NCR)", "Nota de débito (NDE)",
                           "NC/ND por fluctuación de moneda (NCRI/NDEI)"],
           "Proveedor": CAT_IVA_PROV,
           "Moneda": MON,
           "Diferencia": ["Sin diferencia con OC", "Diferencia de precio", "Diferencia de cantidad"]},
      res="Factura registrada con control de 3 vías (OC, remito, factura); crédito en la cuenta corriente del proveedor, libro IVA compras, percepciones y asiento.",
      neg_std=["duplicado", "periodo", "anular_aplicado"]),
]
P["6.03"] = [
    A("Liquidar cuenta y orden (CyO)",
      ev=["clsHistoricoCompCVDS|*|C:LIQTER", "clsHistoricoCompCVDS|*|V:LIQTER", "clsHistoricoCompCVDS|*|V:ANULIQ", "clsHistoricoCompCVDS|*|V:NDECYO", "clsHistoricoCompCVDS|*|V:NCRCYO", "clsComisionDS|*|*"],
      tab=["historico_comp_cv", "historico_comp_cv_articulos", "comisiones"],
      var={"Mandante": ["Proveedor A (ej. Nidera)", "Proveedor B (ej. DOW)"],
           "Comprobante": ["Liquidación de venta por CyO (LIQTER)", "ND/NC de liquidación CyO", "Cancela pendientes de liquidar (ANULIQ)"],
           "Comisión": ["% sobre venta", "Por rubro o artículo"]},
      res="Liquidación al mandante de las ventas por cuenta y orden del período, con la comisión de THSA; cancela los pendientes de liquidar.",
      neg=[("Liquidar ventas no cobradas", "Incluir ventas CyO pendientes de cobro cuando el contrato exige cobradas.", "Las excluye según el parámetro del mandante.")]),
]
P["6.04"] = [
    A("Devolución de mercadería al proveedor",
      ev=["clsHistoricoCompCVDS|*|C:RDE", "clsHistoricoCompCVDS|*|C:NCRDEV"], tab=["historico_comp_cv", "stock_disponible"],
      var={"Motivo": ["Producto fallado", "Exceso de pedido", "Vencido"], "Facturada": ["Mercadería ya facturada (requiere NC)", "Pendiente de facturar"]},
      res="Remito de devolución (salida de stock) y nota de crédito del proveedor vinculada; ajusta OC, stock y cuenta corriente.",
      neg_std=["stock"]),
]
P["6.05"] = [
    A("Pagar a proveedores de insumos",
      ev=["clsHistoricoTesoreriaDS|*|OP", "clsHistoricoTesoreriaDS|*|PVP", "clsHistoricoTesoreriaDS|*|OPUD"],
      tab=["historico_c_tesoreria", "historico_c_tesoreria_pagos", "historico_c_tesoreria_retenc"],
      var={"Moneda": ["Pesos", "Dólares (OPUD)", "Factura en USD pagada en pesos"],
           "Medio de pago": MEDIO_PAGO_EG,
           "Retenciones": ["Con retenciones (Ganancias 78, IVA 42, IIBB 60)", "Proveedor con certificado de exclusión"]},
      res="Orden de pago que cancela facturas; calcula retenciones, emite certificados, genera el movimiento bancario (Interbanking/E-Cheq) y el asiento, incluida la diferencia de cambio si corresponde.",
      neg_std=["anular", "permiso"]),
]

# ---------------------------------------------------------------- Insumos - Stock (7, 8, 10, 11, 12)
P["7.01"] = [
    A("Registrar ingreso de mercadería (remito de entrada)",
      ev=["clsHistoricoCompCVDS|*|C:REM", "clsHistoricoCompCVDS|*|C:REMSC", "clsArticuloPartidaDS|*|*"],
      tab=["historico_comp_cv", "stock_disponible", "articulos_partidas", "transacciones_senasa"],
      var={"Origen": ["Contra OC confirmada", "Remito sin confirmar (REMSC)"],
           "Control de partida": ["Artículo con partida y vencimiento", "Artículo sin partida"],
           "Depósito": ["Depósito propio", "Depósito de terceros"],
           "Recepción": ["Total", "Parcial"]},
      res="Stock ingresado al depósito con partida y vencimiento; la OC queda recibida total o parcialmente y se informa a SENASA si corresponde.",
      neg=[("Recibir más que lo pedido", "Recibir una cantidad mayor que la pendiente de la OC.", "Bloquea o pide autorización según la tolerancia.")]),
]
P["8.01"] = [
    A("Gestionar stocks (consulta, ajuste e inventario)",
      ev=["clsDepositoDS|*|*", "clsHistoricoCompCVDS|*|C:AJREM2", "clsHistoricoCompCVDS|*|V:AJREM"], tab=["stock_disponible", "articulos", "articulos_partidas"],
      var={"Operación": ["Consulta disponible / comprometido / en tránsito", "Ajuste por inventario", "Bloqueo de partida vencida"],
           "Depósito": ["Depósito propio", "Depósito de terceros", "Depósito de producción (campo)"]},
      res="Stock por depósito y partida, con disponible, pendiente de remitir, pendiente de recibir, en tránsito y préstamos; los ajustes quedan valorizados y contabilizados."),
]
P["8.01"].append(
    A("Consumo interno de insumos, combustible y suministros",
      ev=["clsHistoricoCompCVDS|*|V:FIC", "clsHistoricoCompCVDS|*|V:NIC", "clsHistoricoCompCVDS|*|V:PSU", "clsHistoricoCompCVDS|*|V:ANUPSU"],
      tab=["historico_comp_cv", "stock_disponible", "centros_costos"],
      var={"Comprobante": ["Pedido de suministros (PSU)", "Factura interna de consumo (FIC)", "NC interna de consumo (NIC)"],
           "Destino": ["Sucursal o planta (gasto)", "Vehículo / maquinaria propia"]},
      res="Baja de stock por consumo interno, valorizada al costo e imputada al centro de costo del sector consumidor.",
      neg_std=["stock"]))

P["8.02"] = [
    A("Trazabilidad SENASA (agroquímicos y semillas)",
      ev=["clsHistoricoCompCVDS||"], tab=["transacciones_senasa", "transacciones_senasa_detalle", "operaciones_senasa", "articulos_gtin"],
      var={"Transacción": ["Recepción", "Despacho", "Destrucción de envase"], "Respuesta": ["Confirmada", "Rechazada"]},
      res="Transacción informada al web service de SENASA con GTIN, serie y GLN; el comprobante guarda el ID de transacción confirmado.",
      neg=[("Caída del web service SENASA", "Emitir el remito sin respuesta de SENASA.", "Queda pendiente de informar con reintento.")]),
]
P["8.03"] = [
    A("Integración Talamus",
      ev=[], tab=[], var={"Operación": ["Envío de stock", "Recepción de novedades"]},
      res="A definir con el usuario clave: no se encontró evidencia en las tablas ni en la auditoría de ALG."),
]
P["8.04"] = [
    A("Custodia de mercadería de proveedores y productores",
      ev=["clsHistoricoCompCVDS|*|V:RICUST", "clsHistoricoCompCVDS|*|V:RSCUST", "clsHistoricoCompCVDS|*|C:RICUST", "clsHistoricoCompCVDS|*|C:RSCUST"],
      tab=["historico_comp_cv", "stock_disponible"],
      var={"Dueño": ["Proveedor", "Productor"], "Movimiento": ["Ingreso a custodia (RICUST)", "Salida de custodia (RSCUST)"]},
      res="El stock en custodia se registra separado del stock propio (no valoriza ni se vende) y el saldo por dueño es consultable."),
]
P["10.01"] = [
    A("Transferencia entre depósitos",
      ev=["clsHistoricoCompCVDS|*|V:REMTRA", "clsHistoricoCompCVDS|*|C:REMTRA", "clsHistoricoCompCVDS|*|V:REMTRE", "clsHistoricoCompCVDS|*|V:SDD"], tab=["historico_comp_cv", "stock_disponible"],
      var={"Producto": ["Insumos", "Combustible (REMTRE)"], "Recepción": ["En el día", "Mercadería en tránsito"]},
      res="Remito de salida de transferencia y remito de entrada en el destino; el stock queda en tránsito hasta la recepción.",
      neg_std=["stock"]),
]
P["10.02"] = [
    A("Programación de cargas de insumos",
      ev=["clsHistoricoCompCVDS|*|V:SD", "clsHistoricoCompCVDS|*|V:OD", "clsHistoricoCompCVDS|*|C:OD", "clsResmaDS|*|*"], tab=["historico_comp_cv", "resmas", "resmas_detalle"],
      var={"Documento": ["Solicitud de despacho (SD)", "Orden de despacho venta (OD V)", "Orden de despacho compra (OD C)"],
           "Entrega": ["Retira el cliente", "Reparto THSA", "Entrega directa del proveedor"]},
      res="Carga programada con orden de despacho, vehículo y fecha; reserva el stock y alimenta la emisión de remitos."),
]
P["11.01"] = [
    A("Remitir insumos (remito de salida)",
      ev=["clsHistoricoCompCVDS|*|V:REM", "clsHistoricoCompCVDS|*|V:REMX2", "clsHistoricoCompCVDS|*|V:REMM", "clsHistoricoCompCVDS|UpdateCOT|*"],
      tab=["historico_comp_cv", "historico_comp_cv_articulos", "stock_disponible"],
      var={"Origen": ["Contra pedido autorizado", "Remito a campo (REMX2)", "Remito manual (REMM)"],
           "Partida": ["Con partida y vencimiento", "Sin partida"],
           "COT ARBA": ["Requiere COT", "No requiere COT"],
           "Tipo de operación": ["Venta", "Cuenta y Orden"]},
      res="Remito de salida que descuenta stock y cumple el pedido; obtiene el código COT de ARBA e informa a SENASA si corresponde.",
      neg_std=["stock", "anular"]),
]
P["12.01"] = [
    A("Transformación de productos - semillas (producción propia)",
      ev=["clsHistoricoCompCVDS|*|C:ELAENT", "clsHistoricoCompCVDS|*|C:ELASAL", "clsHistoricoCompCVDS|ElaborarProducto|*", "clsHistoricoCompCVDS|*|V:PEI", "clsHistoricoCompCVDS|*|V:PEI2", "clsHistoricoCompCVDS|*|V:FACPRO", "clsHistoricoCompCVDS|*|V:ANUPEI"],
      tab=["historico_comp_cv", "articulos", "articulos_partidas", "articulos_variedades", "informacion_biotecnologias"],
      var={"Etapa": ["Pedido de producción propia (PEI)", "Elaboración: consumo de materia prima (ELASAL)", "Elaboración: alta de producto terminado (ELAENT)"],
           "Insumo": ["Grano propio (de planta)", "Curasemilla / inoculante"],
           "Biotecnología": ["Con biotecnología (regalías)", "Convencional"]},
      res="Consume materia prima y genera producto terminado con partida, variedad y costo de elaboración; deja la trazabilidad del lote.",
      neg_std=["stock"]),
]

# ---------------------------------------------------------------- Insumos - Venta (9)
P["9.01"] = [
    A("Venta de insumos (cotización y pedido)",
      ev=["clsHistoricoCompCVDS|Emitir|V:PED", "clsHistoricoCompCVDS|*|V:CTZ", "clsHistoricoCompCVDS|*|V:PER", "clsHistoricoCompCVDS|*|V:ANUPED"],
      tab=["historico_comp_cv", "historico_comp_cv_articulos", "articulos_precios", "lista_precios"],
      var={"Moneda": MON,
           "Condición de venta": ["7 días corridos", "Fecha cierta / plazo", "Canje por insumos y/o servicios", "Insumos transferencia", "Tarjeta agro"],
           "Rubro": RUBRO_INS,
           "Cliente": CAT_IVA[:3],
           "Tipo de operación": ["Venta", "Cuenta y Orden"],
           "Entrega": ["Retira en depósito", "Entrega en campo"]},
      res="Pedido (PED) con precio de lista o bonificado, condición y vencimiento; reserva stock y queda pendiente de autorización comercial y crediticia.",
      fijos=[("Cotización convertida en pedido", "Emitir una cotización (CTZ), confirmarla (CCTZ) y convertirla en pedido.", "El pedido hereda precios y condiciones de la cotización."),
             ("Pedido de reserva", "Emitir un pedido de reserva (PER) para una entrega futura.", "Compromete stock sin facturar.")],
      neg_std=["obligatorios", "anular"]),
]
P["9.02"] = [
    A("Autorización de pedidos (stock, precio, vencimiento, crédito)",
      ev=["clsHistoricoCompCVDS|AutorizarComprobante|V:PED", "clsHistoricoCompCVDS|MarcarComprobante|V:PED"], tab=["historico_comp_cv", "tickets_autorizacion"],
      var={"Motivo de bloqueo": ["Precio menor que el mínimo", "Vencimiento mayor que el permitido", "Sin stock", "Excede límite de crédito", "Deuda vencida"],
           "Autorizador": ["Mesa de Insumos", "Créditos"]},
      res="El pedido bloqueado queda en la bandeja del autorizador; al aprobar se libera para remitir y facturar, con registro de quién autorizó y por qué.",
      fijos=[("Rechazo", "El autorizador rechaza el pedido.", "El pedido no puede remitirse y el vendedor recibe el motivo.")],
      neg_std=["permiso"]),
]
P["9.03"] = [
    A("Facturar insumos a productores",
      ev=["clsHistoricoCompCVDS|Emitir|V:FAC", "clsHistoricoCompCVDS|Emitir|V:FACTER", "clsHistoricoCompCVDS|Emitir|V:FACSER", "clsHistoricoCompCVDS|Emitir|V:NDEPER"],
      tab=["historico_comp_cv", "historico_comp_cv_articulos", "historico_comp_cv_percepciones", "libros_iva"],
      var={"Comprobante": ["Factura (FAC)", "Factura por Cuenta y Orden (FACTER)", "Factura de servicio (FACSER)"],
           "Cliente": CAT_IVA,
           "Moneda": MON,
           "Percepciones": ["Percepción IVA (493)", "Percepción IIBB Buenos Aires (63)", "Sin percepción"],
           "Origen": ["Contra remito", "Factura anticipada (remite después)"]},
      res="Factura electrónica con CAE; débito en la cuenta corriente (Agronomía), percepciones según padrón, libro IVA ventas, costo de venta y asiento.",
      neg_std=["afip", "credito", "anular", "periodo"]),
]
P["9.04"] = [
    A("Facturas especiales, notas de crédito y débito",
      ev=["clsHistoricoCompCVDS|Emitir|V:NCR", "clsHistoricoCompCVDS|Emitir|V:NDE", "clsHistoricoCompCVDS|Emitir|V:NCBON", "clsHistoricoCompCVDS|Emitir|V:AJFAC", "clsHistoricoCompCVDS|*|V:NCRTER", "clsHistoricoCompCVDS|*|V:FACG"],
      tab=["historico_comp_cv", "historico_comp_cv_afectacion"],
      var={"Comprobante": ["NC comercial (NCR)", "ND comercial (NDE)", "NC por bonificación (NCBON)", "Ajuste de factura (AJFAC)", "Factura general (FACG)"],
           "Afectación": ["Afecta una factura", "Sin comprobante de origen"],
           "Cliente": CAT_IVA[:3]},
      res="Comprobante electrónico que ajusta saldo e IVA; si afecta una factura queda vinculado y revierte percepciones proporcionales.",
      neg_std=["afip", "permiso"]),
]
P["9.05"] = [
    A("Cobro a productores",
      ev=["clsHistoricoTesoreriaDS|*|RI", "clsHistoricoTesoreriaDS|*|RIS", "clsHistoricoTesoreriaDS|*|TCC", "clsHistoricoTesoreriaDS|*|APC", "clsHistoricoTesoreriaDS|*|PASE"],
      tab=["historico_c_tesoreria", "historico_c_tesoreria_pagos", "historico_c_tesoreria_cta_cte", "movimientos_ctas_ctes"],
      var={"Comprobante": ["Recibo casa central (RI)", "Recibo sucursal (RIS)", "Aplicación de pago en especie (TCC)", "Aplicación misma cuenta corriente (APC)", "Pase entre cuentas corrientes (PASE)"],
           "Medio": MEDIO_PAGO_IN,
           "Moneda": ["Pesos", "Dólares (RIUD)"],
           "Imputación": ["A factura vencida", "A cuenta (anticipo)"]},
      res="Cobro registrado y aplicado a facturas; actualiza la cuenta corriente, el fondo o el banco y genera el asiento.",
      neg_std=["anular_aplicado"]),
]
P["9.06"] = [
    A("Devoluciones de productores",
      ev=["clsHistoricoCompCVDS|*|V:RDE", "clsHistoricoCompCVDS|*|V:NCRDEV", "clsHistoricoCompCVDS|*|V:NDEV", "clsHistoricoCompCVDS|*|V:RDEX"],
      tab=["historico_comp_cv", "stock_disponible"],
      var={"Origen": ["Devolución en depósito (RDE)", "Devolución desde campo (RDEX)"], "Facturado": ["Ya facturado (NCRDEV)", "No facturado (NDEV)"],
           "Estado del producto": ["Apto para reventa", "No apto (cuarentena)"]},
      res="Reingreso de stock, nota de crédito vinculada a la factura y ajuste de la cuenta corriente; el producto no apto queda bloqueado.",
      neg=[("Devolver más de lo remitido", "Devolver una cantidad mayor que la remitida al productor.", "El sistema bloquea.")]),
]

# ---------------------------------------------------------------- Combustible (13, 14, 15)
P["13.01"] = [
    A("Compra de combustible",
      ev=["clsHistoricoCompCVDS|*|C:OCES", "clsHistoricoCompCVDS|*|C:FACEST", "clsHistoricoCompCVDS|*|C:REMTRE", "clsInterfazPetrobrasDS|*|*"],
      tab=["historico_comp_cv", "surtidores", "stock_disponible"],
      var={"Comprobante": ["Orden de compra EESS (OCES)", "Factura EESS (FACEST)", "Interfaz del proveedor (Petrobras)"],
           "Producto": ["Diesel", "Euro Diesel", "Nafta"],
           "Impuestos internos": ["Con impuestos internos y combustibles", "Sin impuestos internos"]},
      res="OC y factura de combustible con impuestos internos y percepciones; ingreso al tanque de la estación de servicio.",
      neg_std=["duplicado"]),
]
P["14.01"] = [
    A("Devolución de combustible al proveedor",
      ev=["clsHistoricoCompCVDS|*|C:NCREST"], tab=["historico_comp_cv"],
      var={"Motivo": ["Diferencia de calidad", "Diferencia de cantidad"]},
      res="NC del proveedor vinculada y ajuste de stock del tanque."),
]
P["15.01"] = [
    A("Devoluciones de clientes en la estación de servicio",
      ev=["clsHistoricoCompCVDS|*|V:RDES", "clsHistoricoCompCVDS|*|V:NES", "clsHistoricoCompCVDS|*|V:NEC", "clsHistoricoCompCVDS|*|V:NEO"],
      tab=["historico_comp_cv"],
      var={"Comprobante": ["Remito de devolución EESS (RDES)", "NC EESS (NES)", "NC contado EESS (NEC/NEO)"]},
      res="Reingreso de stock y NC al cliente (contado o cuenta corriente)."),
]
P["15.02"] = [
    A("Venta de combustible - pedidos",
      ev=["clsHistoricoCompCVDS|*|V:PES", "clsHistoricoCompCVDS|*|V:PSC", "clsHistoricoCompCVDS|*|V:PEC", "clsHistoricoCompCVDS|*|V:VALE"],
      tab=["historico_comp_cv"],
      var={"Pedido": ["Pedido EESS (PES)", "Pedido sin confirmar (PSC)", "Pedido confirmado (PEC)", "Vale de combustible (VALE)"],
           "Entrega": ["En surtidor", "Camión cisterna (Camión LG)"]},
      res="Pedido de combustible autorizado por crédito; reserva el producto para remitir o despachar.",
      neg_std=["credito"]),
]
P["15.03"] = [
    A("Facturar combustible a productores",
      ev=["clsHistoricoCompCVDS|Emitir|V:FES", "clsHistoricoCompCVDS|*|V:RES", "clsHistoricoCompCVDS|*|V:RSC"],
      tab=["historico_comp_cv", "historico_comp_cv_percepciones"],
      var={"Comprobante": ["Factura EESS cuenta corriente (FES)", "Remito EESS (RES)"], "Cliente": CAT_IVA[:3]},
      res="Remito y factura a cuenta corriente con impuestos internos discriminados (13001/13003/13007) y percepciones.",
      neg_std=["afip"]),
]
P["15.04"] = [
    A("Despacho y facturación en la estación de servicio (caja diaria)",
      ev=["clsHistoricoCompCVDS|Emitir|V:FEO", "clsHistoricoCompCVDS|Emitir|V:FEC", "clsHistoricoCompCVDS|Emitir|V:FED", "clsHistoricoCompCVDS|Emitir|V:FET", "clsHistoricoCompCVDS|Emitir|V:CS",
          "clsPlanillaCajaDS|*|*", "clsHistoricoTesoreriaDS|*|RIES", "clsHistoricoTesoreriaDS|*|TFLG"],
      tab=["historico_comp_cv", "planillas_de_caja", "surtidores", "cajas"],
      var={"Comprobante": ["Factura contado otros medios (FEO)", "Factura contado (FEC)", "Factura directa (FED)", "Factura transporte (FET)"],
           "Medio de cobro": ["Efectivo", "Tarjeta de débito/crédito (Visa/Master/Amex/Nativa/Cabal)", "Billetera virtual (QR)"],
           "Cliente": ["Consumidor Final", "Responsable Inscripto"]},
      res="Despacho facturado con CAE; al cierre de surtidores (CS) y de caja se concilian los litros con las ventas, se emite el recibo RIES y se transfieren fondos a casa central (TFLG).",
      fijos=[("Apertura y cierre de caja", "Abrir la planilla de caja, operar el turno y cerrarla.", "La planilla cierra sin diferencias o con la diferencia registrada."),
             ("Cierre de surtidores con diferencia", "Los litros de los surtidores no coinciden con lo facturado.", "Registra la diferencia y la reporta.")],
      neg_std=["afip"]),
]

# ---------------------------------------------------------------- Compras Generales (1)
P["1.01"] = [
    A("Comprar servicios y materiales (solicitud y OC general)",
      ev=["clsHistoricoCompCVDS|*|C:SP", "clsHistoricoCompCVDS|*|C:OCG"], tab=["historico_comp_cv", "centros_costos"],
      var={"Tipo": ["Material de consumo", "Servicio", "Bien de uso"],
           "Imputación": ["Centro de costo único", "Varios centros de costo"],
           "Autorización": AUT,
           "Moneda": MON},
      res="Solicitud de pedido (SP) aprobada y OC general (OCG) con centro de costo; compromete presupuesto.",
      neg_std=["permiso", "obligatorios"]),
]
P["1.02"] = [
    A("Registrar ingreso y devolución de compras generales",
      ev=["clsHistoricoCompCVDS|*|C:REMCG"], tab=["historico_comp_cv"],
      var={"Movimiento": ["Recepción total", "Recepción parcial", "Devolución"]},
      res="Remito de entrada de compras generales (REMCG) contra la OCG; habilita registrar la factura."),
]
P["1.03"] = [
    A("Registrar factura y NC de compras generales",
      ev=["clsHistoricoCompCVDS|*|C:FAG", "clsHistoricoCompCVDS|*|C:FAGGAS", "clsHistoricoCompCVDS|*|C:FAGSER", "clsHistoricoCompCVDS|*|C:FAGMAN",
          "clsHistoricoCompCVDS|*|C:FAGCOM", "clsHistoricoCompCVDS|*|C:FACOCG", "clsHistoricoCompCVDS|*|C:FAD", "clsHistoricoCompCVDS|*|C:FAD2"],
      tab=["historico_comp_cv", "libros_iva", "asientos_detalle_cc"],
      var={"Comprobante": ["FAG de gastos (FAGGAS)", "FAG de servicios (FAGSER)", "FAG de mantenimiento (FAGMAN)", "FAG sin OC (FAGCOM)",
                           "Factura con OCG (FACOCG)", "Factura de uso directo (FAD)"],
           "Proveedor": CAT_IVA_PROV,
           "Autorización": ["Autoriza el responsable del centro de costo", "Sin autorización requerida"]},
      res="Factura de gastos imputada a cuenta contable y centro de costo; autorizada, queda disponible para previsión de pago.",
      neg_std=["duplicado", "periodo", "anular"]),
]
P["1.04"] = [
    A("Pagar compras generales",
      ev=["clsHistoricoTesoreriaDS|*|PVP", "clsHistoricoTesoreriaDS|*|PV", "clsHistoricoTesoreriaDS|ActualizarEstado|*", "clsHistoricoTesoreriaDS|UpdateExportadoInterbanking|*"],
      tab=["historico_c_tesoreria", "historico_c_tesoreria_estados", "historico_c_tesoreria_pagos"],
      var={"Comprobante": ["Previsión de pagos (PVP)", "Pagos varios (PV)", "Orden de pago (OP)"],
           "Medio": MEDIO_PAGO_EG[:2],
           "Estado": ["Previsto → aprobado → pagado", "Rechazado"]},
      res="La previsión de pago pasa por sus estados hasta el pago; el archivo de Interbanking se exporta y el pago queda conciliable."),
]

# ---------------------------------------------------------------- RR.HH. (17)
P["17.01"] = [
    A("Liquidación de haberes - pago e interfaz contable",
      ev=[], tab=["importacion_asientos", "importacion_asientos_detalle"],
      var={"Concepto": ["Sueldos", "SAC", "Cargas sociales (F.931)"], "Pago": ["Acreditación bancaria", "Cheque"]},
      res="Asiento de sueldos importado desde el sistema de liquidación; pago a empleados y organismos (SUSS 755) registrado en tesorería."),
]

# ---------------------------------------------------------------- Impuestos (20)
P["20.01"] = [
    A("Parametrizar normativas vigentes (IVA, Ganancias, IIBB, SISA)",
      ev=["clsRegimenDS|*|*", "clsRegimenEscalaDS|*|*", "clsCategoriaIVADS|*|*", "clsCategoriaGananciasDS|*|*"],
      tab=["impuestos", "impuestos_regimenes", "regimenes_escalas", "categorias_iva", "categorias_ganancias", "categorias_ingresos_brutos"],
      var={"Impuesto": ["IVA (767)", "Ganancias (217)", "IIBB Buenos Aires (10303)", "IIBB Santa Fe / Córdoba / La Pampa", "SISA granos"],
           "Tipo": ["Retención", "Percepción"],
           "Cambio": ["Nueva alícuota con vigencia", "Nuevo régimen"]},
      res="Régimen con alícuotas y escalas por vigencia; las operaciones posteriores a la vigencia usan el nuevo valor y las anteriores no cambian."),
]
P["20.02"] = [
    A("Posición de IVA y libro IVA digital",
      ev=["clsLibroIvaDS|*|*"], tab=["libros_iva", "libros_iva_alicuotas", "libros_iva_otros_importes"],
      var={"Libro": ["Compras", "Ventas"], "Ajuste": ["Sin ajustes", "Baja o modificación de registro"]},
      res="Libro IVA digital exportable para AFIP/ARCA; posición mensual con débito, crédito, retenciones y percepciones."),
]
P["20.03"] = [
    A("Posición de IIBB (Convenio Multilateral)",
      ev=[], tab=["retenciones_percepciones", "impuestos_regimenes"],
      var={"Jurisdicción": ["Buenos Aires (ARBA)", "Santa Fe", "La Pampa", "Córdoba"], "Régimen": ["Percepciones", "Retenciones", "SIRCREB / SIRTAC"]},
      res="Posición por jurisdicción con base imponible, percepciones y retenciones sufridas y DDJJ exportables (SIFERE)."),
]
P["20.04"] = [
    A("Retenciones y percepciones (emisión, sufridas, SIRE)",
      ev=["clsRetencionPercepcionDS|*|*", "clsHistoricoTesoreriaDS|*|RR"], tab=["retenciones_percepciones", "retenciones_percepciones_lpgan", "historico_c_tesoreria_retenc"],
      var={"Tipo": ["Retención emitida (E)", "Retención sufrida (R)", "Percepción emitida"],
           "Impuesto": ["Ganancias", "IVA", "IIBB", "SUSS"],
           "Situación del sujeto": ["Alcanzado", "Con certificado de exclusión", "Sujeto en padrón SISA Estado 2"]},
      res="Retención o percepción calculada, certificado emitido y exportación a SICORE/SIRE/ARBA.",
      neg=[("Retención sobre monto menor al mínimo", "Pagar por debajo del mínimo no sujeto a retención.", "No retiene.")]),
]
P["20.05"] = [
    A("Importación de padrones (ARBA, SISA, exclusiones)",
      ev=["clsClienteProveedorDS|Modif|*", "clsProductorDS|Modif|*"], tab=["padron_sisa", "productores", "clientes_proveedores"],
      var={"Padrón": ["ARBA percepción/retención", "SISA (estados 1/2/3)", "Santa Fe PARP", "Exclusiones Ganancias/IVA"],
           "Frecuencia": ["Mensual", "Diaria"]},
      res="Padrón importado y alícuotas por CUIT actualizadas con vigencia; queda el log de importación (hoy son más de 750.000 modificaciones por año en ALG).",
      neg=[("Archivo con formato inválido", "Importar un archivo con estructura incorrecta.", "Rechaza el archivo completo sin dejar actualizaciones a medias.")]),
]

# ---------------------------------------------------------------- Créditos y Finanzas (19)
P["19.01"] = [
    A("Planificación financiera y posiciones",
      ev=["clsHistoricoTesoreriaDS|*|PVP"], tab=["cf_modelos", "cf_proyecciones", "cf_proyecciones_detalle", "cf_componentes"],
      var={"Horizonte": ["Semanal", "Mensual"], "Moneda": MON},
      res="Cash-flow proyectado con previsiones de pago, cobros a vencer y posiciones de granos; comparable con lo real."),
]
P["19.02"] = [
    A("ABM de cuentas corrientes (productores, clientes, proveedores)",
      ev=["clsProductorDS|Alta|*", "clsClienteProveedorDS|Alta|*", "clsCategoriaEntidadDS|*|*", "clsMovimientosCtasCtesDS|*|*"],
      tab=["productores", "clientes_proveedores", "tipos_de_ctas_ctes", "categorias_entidades"],
      var={"Entidad": ["Productor", "Cliente", "Proveedor"],
           "Condición IVA": CAT_IVA,
           "Tipo de cuenta corriente": CTA_CTE,
           "Persona": ["Persona humana", "Persona jurídica"]},
      res="Entidad dada de alta con CUIT validado, condición frente a IVA, Ganancias e IIBB, cuentas corrientes habilitadas y datos bancarios (CBU).",
      neg=[("CUIT duplicado", "Dar de alta una entidad con un CUIT existente.", "El sistema bloquea."),
           ("CUIT inválido", "Ingresar un CUIT con dígito verificador incorrecto.", "El sistema rechaza.")]),
]
P["19.03"] = [
    A("Conciliación bancaria",
      ev=["clsResumenBancarioDS|*|*", "clsHistoricoTesoreriaDS|*|GB", "clsHistoricoTesoreriaDS|*|GBA"], tab=["resumen_bancario", "resumen_bancario_detalle", "operaciones_bancarias"],
      var={"Origen del resumen": ["Importación automática", "Carga manual"],
           "Partida": ["Coincide con un movimiento", "Gasto bancario sin registrar (GB/GBA)", "Movimiento no imputable"]},
      res="Resumen importado y conciliado; los gastos bancarios generan el comprobante GB automático con IVA y el impuesto a los débitos y créditos.",
      neg=[("Conciliar un período cerrado", "Modificar una conciliación de un período cerrado.", "Requiere reabrir el período.")]),
]
P["19.04"] = [
    A("Manejo de chequeras y cheques (incluido E-Cheq)",
      ev=["clsChequeraDS|*|*", "clsChequeAnuladoDS|*|*", "clsModeloExpEcheqDS|*|*"], tab=["chequeras", "cheques_anulados"],
      var={"Instrumento": ["Chequera física", "E-Cheq"], "Operación": ["Alta de chequera", "Anulación de cheque", "Cheque rechazado (R)"]},
      res="Numeración controlada, cheques anulados registrados y E-Cheq exportado al banco según el modelo."),
]
P["19.05"] = [
    A("Cajas y fondos fijos de sucursales",
      ev=["clsHistoricoTesoreriaDS|*|GFF", "clsHistoricoTesoreriaDS|*|RIC", "clsHistoricoTesoreriaDS|*|TFC"], tab=["cajas", "cajas_cuentas", "planillas_de_caja"],
      var={"Operación": ["Gasto de fondo fijo (GFF)", "Reposición (RIC)", "Transferencia de fondos a casa central (TF*)", "Gastos de sucursal (OP*)"],
           "Sucursal": ["Casa central", "Sucursal del interior"]},
      res="Movimientos de caja y fondo fijo por sucursal con rendición y reposición; el saldo de caja concilia con el arqueo."),
]
P["19.06"] = [
    A("Medios electrónicos de pago",
      ev=["clsHistoricoTesoreriaDS|UpdateExportadoInterbanking|*", "clsModeloExpEcheqDS|*|*"], tab=["historico_c_tesoreria_pagos", "metodos_entrega_paylink"],
      var={"Medio": ["Interbanking / DataNet", "E-Cheq", "Paylink", "Billetera virtual (QR)"]},
      res="Archivo de pagos exportado al banco, con estado de exportación por pago para no duplicar."),
]
P["19.07"] = [
    A("Gestión de tarjetas (agro y corporativas)",
      ev=["clsHistoricoTesoreriaDS|*|TTH"], tab=["medios_de_pago", "historico_c_tesoreria"],
      var={"Tarjeta": ["Tarjeta agro (Agronación/Galicia Rural/Procampo)", "Tarjetas Tomás Hnos (TTH)", "Débito/crédito en EESS"],
           "Operación": ["Cobro con tarjeta", "Liquidación del emisor", "Contracargo"]},
      res="Cupones registrados y conciliados con la liquidación de la tarjeta, incluidos aranceles e intereses."),
]
P["19.08"] = [
    A("Emisión de comprobantes financieros",
      ev=["clsHistoricoCompCVDS|Emitir|V:NDEINT", "clsHistoricoCompCVDS|Emitir|V:NDDC", "clsHistoricoCompCVDS|*|V:NCRDC", "clsHistoricoCompCVDS|*|V:NCRDM", "clsHistoricoCompCVDS|*|V:NDEDM", "clsHistoricoCompCVDS|*|V:NCRINT", "clsHistoricoCompCVDS|*|V:NDFIN", "clsHistoricoCompCVDS|*|V:ANTI"],
      tab=["historico_comp_cv"],
      var={"Comprobante": ["ND intereses (NDEINT)", "ND diferencia de cambio (NDDC)", "NC diferencia de cambio (NCRDC)", "Anticipo financiero (ANTI)", "ND anticipo financiero (NDFIN)"],
           "Moneda de origen": MON},
      res="Comprobante financiero electrónico calculado por el sistema (interés o diferencia de cambio) e imputado a la cuenta corriente financiera (7)."),
]
P["19.09"] = [
    A("Registración de comprobantes financieros y bancarios",
      ev=["clsHistoricoCompCVDS|*|C:GB", "clsHistoricoCompCVDS|*|C:GBA", "clsHistoricoCompCVDS|*|C:LG", "clsHistoricoCompCVDS|*|C:NCRFIN"], tab=["historico_comp_cv"],
      var={"Comprobante": ["Gastos bancarios (GB)", "Gastos bancarios automáticos (GBA)", "Liquidación de gastos (LG)", "NC financiera (NCRFIN)"]},
      res="Comprobante registrado con IVA e impuestos bancarios imputados a cuentas contables."),
]
P["19.10"] = [
    A("Aplicación de cuentas",
      ev=["clsHistoricoTesoreriaDS|*|APC", "clsHistoricoTesoreriaDS|*|PASE", "clsHistoricoTesoreriaDS|*|CTC", "clsHistoricoTesoreriaDS|*|TCT", "clsHistoricoTesoreriaDS|*|TCD"],
      tab=["historico_c_tesoreria_cta_cte", "movimientos_ctas_ctes"],
      var={"Comprobante": ["Aplicación misma cuenta corriente (APC)", "Pase entre cuentas corrientes (PASE)", "Cuenta contable a cuenta corriente (CTC)",
                           "Cuenta corriente a cuenta contable (TCT)", "Aplicación en U$D (TCD)"],
           "Moneda": MON},
      res="Débitos y créditos aplicados entre sí o entre cuentas corrientes; saldos actualizados sin movimiento de fondos y con diferencia de cambio si corresponde.",
      neg_std=["anular"]),
]
P["19.11"] = [
    A("Viáticos y rendición de gastos",
      ev=["clsLiquidacionGastosDS|*|*", "clsHistoricoTesoreriaDS|*|GFF"], tab=["liquidacion_gastos", "historico_comp_cv"],
      var={"Rendición": ["Con comprobantes de terceros", "Viático fijo"], "Pago": ["Anticipo y rendición", "Reintegro"]},
      res="Liquidación de gastos (LG) con comprobantes imputados a centro de costo y pago o reintegro al empleado."),
]
P["19.12"] = [
    A("Moneda y tipo de cambio",
      ev=["clsMonedaDS|*|*", "clsAsientoDS|GenerarAsientoDiferenciaCambio|*"], tab=["monedas", "monedas_cotizaciones"],
      var={"Cotización": ["Dólar divisa vendedor", "Dólar comprador BNA", "Dólar MAT"], "Uso": ["Emisión", "Ajuste / diferencia de cambio al cierre"]},
      res="Cotización diaria cargada (automática o manual), con la que se valúan comprobantes y se calcula la diferencia de cambio.",
      neg_std=["tc"]),
]
P["19.13"] = [
    A("Gestión de deuda e intereses",
      ev=["clsInteresesEstimadosDS|*|*", "clsTipoInteresDS|*|*", "clsHistoricoCompCVDS|Emitir|V:NDEINT", "clsHistoricoTesoreriaDS|*|REFI"],
      tab=["intereses_estimados_cab", "intereses_estimados_cal", "tipos_interes", "tipos_interes_detalle"],
      var={"Tasa": ["Pesos tasa general", "USD (6% a 12%)"], "Situación": ["Deuda vencida", "Refinanciación (REFI)", "Bonificación de intereses (BONINT)"]},
      res="Intereses estimados por cliente y cuenta corriente, con emisión de ND de intereses o bonificación según la política."),
]
P["19.14"] = [
    A("Autorización de negocios de insumos y combustible",
      ev=["clsHistoricoCompCVDS|AutorizarComprobante|V:PED", "clsHistoricoCompCVDS|AutorizarComprobante|V:PES"], tab=["tickets_autorizacion", "lineas_de_credito"],
      var={"Control": ["Límite de crédito", "Deuda vencida", "Deuda a vencer", "Tasa"], "Negocio": ["Insumos", "Combustible"]},
      res="Pedido evaluado contra la línea de crédito y la deuda; se autoriza o rechaza con registro.",
      neg_std=["credito"]),
]
P["19.15"] = [
    A("Autorización de negocios de granos",
      ev=["clsGrupoDS|*|*", "clsParametroGastoABCDS|Modifica Limites|*"], tab=["grupos_tareas", "parametros_gastos_abc"],
      var={"Control": ["Límite de crédito", "Deuda vencida", "Anticipo financiero sobre granos"]},
      res="Negocio de granos (confirmación, canje, anticipo) autorizado por Créditos según los límites."),
]
P["19.16"] = [
    A("Análisis crediticio (carpeta del cliente)",
      ev=["clsCarpetaDS|*|*", "clsTipoDocumentacionDS|*|*"], tab=["carpetas", "carpetas_archivos", "tipo_documentacion", "lineas_de_credito"],
      var={"Documentación": ["Completa", "Vencida / faltante"], "Resultado": ["Línea aprobada", "Línea rechazada"]},
      res="Carpeta crediticia con documentación adjunta y vencimientos; línea de crédito otorgada por negocio y moneda."),
]

# ---------------------------------------------------------------- Contabilidad (18)
P["18.01"] = [
    A("Extracción de información contable y plan de cuentas",
      ev=["clsCuentaDS|*|*", "clsCentroCostoDS|*|*", "clsAgrupacionContableDS|*|*"], tab=["asientos", "asientos_detalle", "centros_costos", "agrupaciones_contables", "reportes_balances_pers"],
      var={"Reporte": ["Mayor por cuenta", "Por centro de costo", "Balance personalizado"], "Ejercicio": ["Actual", "Anterior"]},
      res="Reportes contables consistentes con los asientos y exportables a Excel."),
]
P["18.02"] = [
    A("Asientos de Créditos y Finanzas",
      ev=["clsHistoricoTesoreriaDS|*|*", "clsAsientoDS|GenerarAsientoDiferenciaCambio|*"], tab=["asientos", "historico_c_tesoreria"],
      var={"Origen": ["Comprobantes de tesorería", "Diferencia de cambio", "Gastos bancarios"]},
      res="Todo comprobante de tesorería tiene su asiento; la diferencia de cambio se genera al cierre."),
]
P["18.03"] = [
    A("Asientos de Insumos y Combustibles",
      ev=["clsAgrupacionContableDS|*|*"], tab=["asientos", "historico_comp_cv", "articulos_cuentas", "agrupaciones_contables_ctas"],
      var={"Origen": ["Facturas de compra y venta", "Costo de ventas", "Ajustes de stock"]},
      res="Asientos de compra, venta y CMV por artículo y agrupación contable; el stock valorizado concilia con la cuenta contable."),
]
P["18.04"] = [
    A("Asientos de Granos",
      ev=["clsImputacion1116DS|*|*", "clsConceptoContratoDS|*|*"], tab=["asientos", "imputacion_1116", "conceptos_contratos_cuentas", "historico_1116bc"],
      var={"Origen": ["Liquidaciones 1116B/C", "Comprobantes de contratos", "Servicios de acopio"]},
      res="Asientos por liquidación y comprobante de contrato según la imputación por especie y planta."),
]
P["18.05"] = [
    A("Asientos de SS.AA.",
      ev=[], tab=["asientos", "historico_comp_campo"],
      var={"Origen": ["OT y facturas de campo", "Distribución de kilos", "Arrendamientos"]},
      res="Asientos de inversión y resultado por campo y actividad, conciliados con la gestión de SS.AA."),
]
P["18.06"] = [
    A("Asientos de Impuestos",
      ev=[], tab=["asientos", "libros_iva", "retenciones_percepciones"],
      var={"Origen": ["Posición IVA", "Retenciones y percepciones", "IIBB"]},
      res="Asientos de liquidación de impuestos y saldos a favor, conciliados con las DDJJ."),
]
P["18.07"] = [
    A("Balance de sumas y saldos",
      ev=["clsAsientoDS|ConfirmarAsiento|*"], tab=["asientos", "asientos_detalle"],
      var={"Corte": ["Mensual", "Anual"], "Moneda": ["Pesos", "Moneda homogénea (ajuste por inflación)"]},
      res="Balance de sumas y saldos cuadrado (debe = haber) por ejercicio y período."),
]
P["18.08"] = [
    A("Cierre contable y bienes de uso (revalúo)",
      ev=["clsEjercicioDS|*|*"], tab=["asientos", "indices_actualizacion", "indices_actualizacion_val"],
      var={"Operación": ["Amortización", "Revalúo / ajuste por inflación", "Apertura y cierre de ejercicio"]},
      res="Asientos de cierre y apertura generados; el ejercicio cerrado queda bloqueado a modificaciones.",
      neg_std=["periodo"]),
]

# ---------------------------------------------------------------- Usuarios clave
# Reemplazan la columna Líder de CalendarioFINAL según la tabla de usuarios clave por área (diciembre 2026).
# Bajas: Paula Balderrin, Federico Cicarelli, Federico Camiletti, Enzo Olagaray, Santiago Paradela.
# Altas: Alejandro Sere (Comercial), Cecilia Hormello y Bautista Riscossa (Mesa Comercial), Felipe Gariboldi
# (Operaciones Plantas), Melisa Pallero (Operaciones Insumos), Zulma Ferrero (Admin / Acopio),
# Tomás Echecury (Tesorería) y Rodrigo Samaniego (Compras Generales).
_COMERCIAL = "Nicolás Algozzino / Carina Montoya / Alejandro Sere"
_MESA_COM = "Leandra Buontempo / Tomás Malaissi / Cecilia Hormello / Bautista Riscossa"
_LOGISTICA = "Maximiliano Baes / Juan Albano / Luisina Loreti"
USUARIOS_CLAVE = {
    **{k: "Cristian Ferrero" for k in ("16.01", "16.02", "16.04", "16.06", "16.08", "16.12")},
    **{k: _COMERCIAL for k in ("2.01", "2.04", "9.01", "9.03", "15.02", "15.03")},
    **{k: _MESA_COM for k in ("2.02", "2.03", "2.05", "5.01")},
    **{k: _LOGISTICA for k in ("2.07", "3.01", "3.02")},
    **{k: "Camila Perez / Zulma Ferrero" for k in ("2.10", "2.13", "2.14", "2.15", "2.16")},
    **{k: "Felipe Gariboldi" for k in ("2.12", "4.02")},
    **{k: "Melisa Pallero" for k in ("10.01", "11.01")},
    **{k: "Florencia Ordoqui" for k in ("6.01", "6.04", "9.02")},
    **{k: "Carolina Vitale / Tomás Echecury" for k in ("2.17", "5.03", "6.05", "9.05", "1.04")},
    **{k: "Gonzalo Perello / Tomás Echecury" for k in ("19.03", "19.04", "19.05", "19.07")},
    **{k: "Sebastián Rengach / Rodrigo Samaniego" for k in ("1.01", "1.02")},
}

# ---------------------------------------------------------------- Transversales (propuestos: no están en CalendarioFINAL)
TRANSVERSALES = [
    dict(orden=99, negocio="Transversal", lider="(a definir)", n0="Seguridad y Accesos", id="T.01", n1="Usuarios, roles, login y auditoría", dias=2),
    dict(orden=99, negocio="Transversal", lider="(a definir)", n0="Maestros", id="T.02", n1="Maestro de artículos y listas de precios", dias=2),
    dict(orden=99, negocio="Transversal", lider="(a definir)", n0="Integraciones", id="T.03", n1="Integraciones externas (SiloHub, entregadores, AFIP/ARCA, ARBA, SENASA, bancos)", dias=3),
]
P["T.01"] = [
    A("Usuarios, roles y control de acceso",
      ev=["Login|*|*", "Logout|*|*", "Login - Clave errónea|*|*", "Login - Usuario bloqueado|*|*", "Login - Usuario no habilitado|*|*", "clsUsuarioDS|*|*", "clsGrupoDS|*|*"],
      tab=["usuarios", "usuarios_grupos", "usuarios_empresas", "grupos_tareas", "grupos_roles", "roles", "menu", "menu_tarea"],
      var={"Evento": ["Login correcto", "Clave errónea (3 intentos)", "Usuario bloqueado", "Usuario inhabilitado"],
           "Tipo de usuario": ["Usuario nominal", "Usuario de servicio / robot (AUTOMATIZACION, SILOHUB)"]},
      res="El acceso se controla por rol y tarea; los intentos fallidos bloquean al usuario y todo queda en la auditoría (usuario, máquina, fecha y hora, acción).",
      fijos=[("Segregación de funciones", "Un mismo usuario intenta emitir y autorizar el mismo comprobante.", "El sistema lo impide según la matriz de roles.")]),
]
P["T.02"] = [
    A("Maestro de artículos, partidas y precios",
      ev=["clsArticuloDS|*|*", "clsArticuloPrecioDS|*|*", "clsRubroSubRubroArticuloDS|*|*", "clsArticulosSustitutosDS|*|*", "clsEquivalenciaDS|*|*"],
      tab=["articulos", "articulos_precios", "articulos_cuentas", "articulos_regimenes", "articulos_sustitutos", "rubros_articulos", "subrubros_articulos", "lista_precios"],
      var={"Tipo de artículo": ["Insumo (I)", "Materia prima (M)", "Producto terminado (P)"],
           "Rubro": ["Semillas", "Fertilizantes", "Agroquímicos", "Estaciones de servicio", "Servicios"],
           "Control": ["Controla stock y partida", "No controla stock"]},
      res="Artículo con unidad, rubro y subrubro, cuentas contables, régimen impositivo, GTIN y precios por lista con vigencia.",
      neg=[("Precio sin vigencia", "Facturar un artículo sin precio vigente en la lista.", "El sistema pide precio manual o bloquea.")]),
]
P["T.03"] = [
    A("Integraciones externas",
      ev=["clsConsultasCerealesDS|*|*", "clsInterfazEntregadoresDS|*|*", "clsInterfazPetrobrasDS|*|*", "clsHistoricoCompCVDS|UpdateCOT|*", "clsHistoricoTesoreriaDS|UpdateExportadoInterbanking|*"],
      tab=["interfaz_entregadores", "interfaz_stop", "transacciones_senasa"],
      var={"Integración": ["Portal / API SiloHub (consultas de cereales)", "Interfaz de entregadores (CPE)", "AFIP/ARCA (CAE, WSLPG, CPE)", "ARBA (COT, padrones)", "SENASA", "Bancos (Interbanking, E-Cheq)", "Proveedor de combustible"],
           "Situación": ["Respuesta OK", "Error o timeout"]},
      res="La integración procesa, registra el log y ante errores reintenta sin duplicar; las consultas de SiloHub (más de 1,9 millones por año) responden dentro del tiempo acordado."),
]

P["5.01"].append(DERIVADOS)
P["18.07"].append(
    A("Asientos manuales, confirmación y reversión",
      ev=["clsAsientoDS|Alta|*", "clsAsientoDS|Modif|*", "clsAsientoDS|Baja|*", "clsAsientoPredefDS|*|*"],
      tab=["asientos", "asientos_detalle", "asientos_detalle_cc"],
      var={"Tipo": ["Asiento manual", "Asiento predefinido", "Reversión de asiento"], "Imputación": ["Con centro de costo", "Sin centro de costo"]},
      res="Asiento balanceado, confirmado por un usuario distinto del que lo cargó, con trazabilidad del origen y de la reversión.",
      neg=[("Asiento desbalanceado", "Grabar un asiento donde el debe es distinto del haber.", "El sistema no permite confirmarlo.")],
      neg_std=["periodo", "permiso"]))
P["T.01"].append(
    A("Parametrización del sistema (tablas, talonarios, tipos de comprobante)",
      ev=["clsTablasDS|*|*", "clsTalonariosDS|*|*", "clsComprobanteCVDS|*|*", "clsComprobanteTesoreriaDS|*|*", "clsDocumentoDS|*|*",
          "clsABMSimpleDS|*|*", "clsSentenciaSQLDS|*|*", "clsTipoCompContratoDS|*|*", "clsConfirmacionVentaTipoDS|*|*"],
      tab=["tablas", "talonarios", "talonarios_documentos", "comprobantes_cv", "comp_tesoreria", "parametros_internos", "sentencias_sql"],
      var={"Objeto": ["Parámetro general", "Talonario / punto de venta", "Tipo de comprobante", "Feriados y calendarios"],
           "Ambiente": ["Producción", "Prueba"]},
      res="Los cambios de parametrización quedan versionados, con usuario y fecha, y solo los hace el rol administrador funcional.",
      neg_std=["permiso"]))

# ====================================================================== CICLOS E2E (script v0, horizontales)
# (id, nombre, negocio, [(N1, acción/rol, paso, datos, resultado esperado, punto de control)])
E2E = [
 ("E2E-01", "Granos: compra primaria al productor hasta el pago", "Granos", [
   ("19.02", "Créditos", "Alta o verificación del productor RI (DP-01) con cuenta corriente 1 ACOPIO", "DP-01", "Productor activo, CUIT validado, padrones aplicados", "Maestros"),
   ("2.01", "Comercial", "Confirmación de venta 'Venta a Fijar' SOJA 30.000 kg, condición 7 días corridos", "DP-01, DP-20", "Confirmación registrada y pendiente de autorización", "CC kilos"),
   ("2.02", "Mesa Comercial", "Autorizar la confirmación y sus condiciones", "", "Confirmación autorizada con trazabilidad", "Autorización"),
   ("2.07", "Logística", "Pedido de cupo y orden de carga desde el campo del productor", "DP-21", "Orden de carga emitida", "Logística"),
   ("4.01", "Operaciones planta", "Ingreso del camión a la planta propia: pesaje y calada", "DP-22", "Ticket de entrada; kilos suman a la cuenta corriente de kilos y al stock", "Stock / CC kilos"),
   ("2.12", "Calidad planta", "Registrar el análisis de calidad del ticket", "", "Mermas y factor calculados", "Calidad"),
   ("2.10", "Administración acopio", "Aplicar el ticket a la confirmación de venta", "", "Kilos aplicados", "CC kilos"),
   ("2.14", "Administración acopio", "Emitir el certificado 1116A (WSLPG)", "", "COE del certificado autorizado", "AFIP/ARCA"),
   ("2.01", "Comercial", "Fijar precio de 30.000 kg (pizarra Rosario)", "", "Kilos fijados", "Precio"),
   ("2.15", "Administración acopio", "Liquidación 1116C con deducciones y retenciones (SISA)", "", "COE de la liquidación; crédito en cuenta corriente; retenciones calculadas", "AFIP / CC / Impuestos"),
   ("2.16", "Administración acopio", "Verificar sellado y derecho de registro", "", "Sellado descontado", "Impuestos"),
   ("2.17", "Tesorería", "Previsión de pago y orden de pago por DataNet", "", "Liquidación cancelada y pago exportado", "Tesorería / Bancos"),
   ("18.04", "Contabilidad", "Verificar asientos de la liquidación y del pago", "", "Asientos balanceados en las cuentas esperadas", "Contabilidad"),
 ]),
 ("E2E-02", "Granos: contrato de venta hasta el cobro", "Granos", [
   ("5.01", "Mesa Comercial", "Contrato de venta disponible contra entrega con corredor, MAIZ 200 tn", "DP-30", "Contrato registrado", "Contratos"),
   ("2.07", "Logística", "Reservar cupos del contrato y emitir órdenes de carga", "", "Cupos reservados", "Logística"),
   ("4.01", "Operaciones planta", "Egreso de planta con CPE hacia el destino", "", "Stock descontado; CPE autorizada", "Stock / AFIP"),
   ("2.08", "Administración", "Informar la descarga en destino (interfaz del entregador)", "", "Descarga registrada con calidad", "Descargas"),
   ("2.10", "Administración", "Aplicar la carta de porte al contrato de venta", "", "Kilos aplicados", "Contratos"),
   ("5.02", "Administración", "Registrar la liquidación parcial del corredor (LP)", "", "Débito al comprador; IVA ventas", "CC / IVA"),
   ("5.02", "Administración", "Registrar la liquidación definitiva (LD) y el ajuste", "", "Contrato liquidado", "CC"),
   ("5.03", "Tesorería", "Recibo de ingreso por transferencia y recibo de retenciones sufridas", "", "Cobro aplicado; retenciones registradas", "Tesorería / Impuestos"),
   ("18.04", "Contabilidad", "Verificar asientos", "", "Asientos correctos", "Contabilidad"),
 ]),
 ("E2E-03", "Insumos: compra al pago", "Insumos", [
   ("6.01", "Mesa de Insumos", "OC agroquímico en USD, financiada a 30 días, circuito comercial, con autorización N1", "DP-02, DP-10", "OC pendiente de autorización", "Compras"),
   ("6.01", "Autorizador N1", "Autorizar la OC", "", "OC autorizada", "Autorización"),
   ("7.01", "Depósito", "Remito de entrada con partida y vencimiento", "DP-10", "Stock ingresado y SENASA informado", "Stock / SENASA"),
   ("6.02", "Administración insumos", "Factura del proveedor contra el remito (control de 3 vías)", "", "Crédito al proveedor; IVA compras", "CC / IVA"),
   ("6.05", "Tesorería", "Orden de pago en pesos con retenciones y diferencia de cambio", "", "Factura cancelada; certificado de retención", "Tesorería / Impuestos"),
   ("18.03", "Contabilidad", "Verificar asientos de compra y pago", "", "Asientos correctos", "Contabilidad"),
 ]),
 ("E2E-04", "Insumos: venta al cobro", "Insumos", [
   ("9.01", "Comercial", "Pedido de semilla en USD a 7 días a productor RI", "DP-01, DP-11", "Pedido emitido; stock reservado", "Ventas / Stock"),
   ("9.02", "Créditos", "El pedido excede el límite: autorizar", "", "Pedido autorizado con registro", "Crédito"),
   ("10.02", "Logística insumos", "Solicitud y orden de despacho", "", "Carga programada", "Logística"),
   ("11.01", "Depósito", "Remito de salida con partida y COT", "", "Stock descontado; COT obtenido", "Stock / ARBA"),
   ("9.03", "Administración", "Factura electrónica con percepciones", "", "CAE obtenido; débito en cuenta corriente", "AFIP / CC / IVA"),
   ("9.05", "Tesorería", "Recibo por cheque de terceros electrónico", "", "Factura cancelada", "Tesorería"),
   ("18.03", "Contabilidad", "Verificar asientos de venta, CMV y cobro", "", "Asientos correctos", "Contabilidad"),
 ]),
 ("E2E-05", "Canje: insumos pagados con granos", "Granos / Insumos", [
   ("9.01", "Comercial", "Pedido de fertilizante con condición canje por insumos y servicios", "DP-01, DP-12", "Pedido con condición canje", "Ventas"),
   ("2.03", "Mesa Comercial", "Autorizar el canje (relación de canje)", "", "Canje autorizado", "Autorización"),
   ("9.03", "Administración", "Facturar el insumo", "", "Deuda en cuenta corriente vinculada al canje", "CC"),
   ("4.01", "Operaciones planta", "Ingreso de granos del productor", "", "Kilos en la cuenta corriente de kilos", "CC kilos"),
   ("2.15", "Administración acopio", "Liquidar los kilos del canje", "", "Crédito al productor", "CC"),
   ("2.17", "Tesorería", "Aplicación de pago en especie (TCC)", "", "Deuda de insumos cancelada con la liquidación", "Tesorería / CC"),
 ]),
 ("E2E-06", "Insumos por cuenta y orden", "Insumos", [
   ("6.01", "Mesa de Insumos", "OC tipo Cuenta y Orden al mandante", "DP-03", "OC CyO emitida", "Compras"),
   ("7.01", "Depósito", "Ingreso de mercadería CyO", "", "Stock CyO separado", "Stock"),
   ("9.03", "Administración", "Factura por cuenta y orden (FACTER) al productor", "", "Factura emitida a nombre del mandante", "Ventas"),
   ("6.03", "Administración insumos", "Liquidación de venta por cuenta y orden (LIQTER) con comisión", "", "Pendientes cancelados; comisión facturada", "CyO"),
 ]),
 ("E2E-07", "Combustible: estación de servicio", "Combustible", [
   ("13.01", "Combustible", "OC y factura de compra de combustible con impuestos internos", "DP-13", "Stock en el tanque", "Compras / Stock"),
   ("15.04", "Playero", "Apertura de caja y despacho con factura contado (QR y tarjeta)", "", "CAE obtenido", "AFIP"),
   ("15.03", "Combustible", "Remito y factura a cuenta corriente a productor", "DP-01", "Débito en cuenta corriente 4 EESS", "CC"),
   ("15.04", "Encargado", "Cierre de surtidores y de caja; recibo RIES y transferencia a central (TFLG)", "", "Caja cuadrada; fondos transferidos", "Tesorería"),
 ]),
 ("E2E-08", "Logística: liquidación de fletes", "Logística", [
   ("3.02", "Logística", "Condición de flete con tarifa CATAC vigente", "DP-23", "Condición vigente", "Tarifas"),
   ("3.01", "Logística", "Pedido de flete y viajes realizados", "", "Viajes registrados", "Logística"),
   ("3.03", "Administración fletes", "Preliquidación de fletes de la quincena", "", "Preliquidación con kilos × tarifa", "Fletes"),
   ("3.03", "Administración fletes", "Factura del transportista contra la preliquidación", "", "Deuda con retención de fletes", "CC / Impuestos"),
   ("3.03", "Administración fletes", "Factura de flete al productor (FACF)", "DP-01", "Débito al productor", "CC"),
   ("1.04", "Tesorería", "Pago al transportista", "", "Factura cancelada", "Tesorería"),
 ]),
 ("E2E-09", "Compras generales al pago", "Compras Generales", [
   ("1.01", "Solicitante", "Solicitud de pedido y OCG de un servicio con centro de costo", "DP-04", "OCG aprobada", "Compras"),
   ("1.02", "Solicitante", "Recepción (REMCG)", "", "Recepción registrada", "Compras"),
   ("1.03", "Administración", "Factura con OCG (FACOCG) autorizada", "", "Gasto imputado al centro de costo", "CC / IVA"),
   ("1.04", "Tesorería", "Previsión de pago, aprobación y pago por Interbanking", "", "Pago exportado", "Bancos"),
 ]),
 ("E2E-10", "Tesorería: bancos y conciliación", "Créditos y Finanzas", [
   ("19.12", "Finanzas", "Cargar la cotización del día", "", "Cotización vigente", "Moneda"),
   ("19.03", "Tesorería", "Importar el resumen bancario", "DP-40", "Movimientos importados", "Bancos"),
   ("19.03", "Tesorería", "Generar gastos bancarios automáticos (GBA) y conciliar", "", "Conciliación sin partidas abiertas injustificadas", "Bancos / Contabilidad"),
   ("19.04", "Tesorería", "Anular un E-Cheq emitido", "", "Cheque anulado y pago revertido", "Bancos"),
 ]),
 ("E2E-11", "SS.AA.: campaña de un campo", "SS.AA.", [
   ("16.01", "SS.AA.", "Sociedad con dos socios 50/50", "DP-50", "Sociedad vigente", "Maestros"),
   ("16.02", "SS.AA.", "Campo arrendado con dos lotes", "DP-51", "Campo y lotes dados de alta", "Maestros"),
   ("16.04", "SS.AA.", "Actividad Soja 1ra 25/26 en los lotes", "", "Plan de siembra cargado", "Planificación"),
   ("16.03", "SS.AA.", "Orden de arrendamiento en quintales de soja", "", "Costo del arrendamiento imputado", "Costos"),
   ("16.08", "SS.AA.", "OT de siembra con semilla de stock THSA", "", "Stock consumido; costo por lote", "Stock / Costos"),
   ("16.12", "SS.AA.", "Cosecha a planta propia", "", "Kilos en la cuenta corriente de kilos de la sociedad", "CC kilos"),
   ("16.13", "SS.AA.", "Distribución de kilos a los socios", "", "Kilos en la cuenta corriente de cada socio", "CC kilos"),
   ("16.14", "SS.AA.", "Cierre de gestión del campo", "", "Margen por lote y actividad", "Gestión"),
 ]),
 ("E2E-12", "Producción de semilla propia", "Insumos", [
   ("12.01", "Producción", "Pedido de producción propia (PEI)", "DP-14", "Pedido emitido", "Producción"),
   ("12.01", "Producción", "Elaboración: salida de grano y curasemilla, entrada de semilla terminada", "", "Producto terminado con partida y costo", "Stock / Costos"),
   ("9.03", "Administración", "Venta de la semilla producida", "DP-01", "Factura emitida", "Ventas"),
 ]),
 ("E2E-13", "Cierre mensual contable e impositivo", "Contabilidad / Impuestos", [
   ("20.05", "Impuestos", "Importar los padrones del mes (ARBA, SISA)", "", "Alícuotas actualizadas", "Impuestos"),
   ("19.08", "Créditos", "ND y NC por diferencia de cambio e intereses", "", "Comprobantes emitidos", "CC"),
   ("20.02", "Impuestos", "Posición IVA y libro IVA digital", "", "Libro generado y cuadrado con contabilidad", "Impuestos"),
   ("20.03", "Impuestos", "Posición IIBB por jurisdicción", "", "DDJJ exportable", "Impuestos"),
   ("20.04", "Impuestos", "Exportar retenciones a SICORE/SIRE", "", "Archivo generado", "Impuestos"),
   ("18.07", "Contabilidad", "Balance de sumas y saldos del mes", "", "Debe = haber; cuentas puente en cero", "Contabilidad"),
 ]),
]

# Datos de prueba (DP) sugeridos para el ambiente del nuevo ERP
DATOS_PRUEBA = [
 ("DP-01", "Productor", "Productor persona jurídica, Responsable Inscripto, con cuentas corrientes 1 ACOPIO, 2 AGRONOMIA y 4 EESS, con CBU, sujeto a padrón ARBA y SISA Estado 1", "productores, clientes_proveedores"),
 ("DP-02", "Proveedor", "Proveedor de agroquímicos RI, factura en USD, sujeto a retención de Ganancias (78) e IVA (42)", "clientes_proveedores"),
 ("DP-03", "Proveedor mandante CyO", "Proveedor mandante de cuenta y orden con lista de costos para liquidación CyO (lista 10)", "clientes_proveedores, lista_precios"),
 ("DP-04", "Proveedor de servicios", "Proveedor de servicios Monotributista", "clientes_proveedores"),
 ("DP-05", "Productor monotributista", "Productor persona humana Monotributista (para validar comprobantes clase C/B)", "productores"),
 ("DP-06", "Productor exento", "Productor Exento / sujeto no categorizado (percepciones especiales)", "productores"),
 ("DP-10", "Artículo agroquímico", "Rubro 3 AGROQUIMICOS, unidad litros, controla stock y partida con vencimiento, GTIN SENASA", "articulos, articulos_partidas, articulos_gtin"),
 ("DP-11", "Artículo semilla", "Rubro 1 SEMILLAS, unidad bolsas/kg, con variedad y biotecnología", "articulos, articulos_variedades"),
 ("DP-12", "Artículo fertilizante", "Rubro 2 FERTILIZANTES, unidad kg/tn", "articulos"),
 ("DP-13", "Combustible", "Rubro 10 ESTACIONES DE SERVICIO, Euro Diesel, impuesto interno 13007", "articulos, surtidores"),
 ("DP-14", "Materia prima semilla", "Tipo M (materia prima) para elaboración de semilla propia", "articulos"),
 ("DP-20", "Especie y cosecha", "SOJA cosecha 2526 / MAIZ 2526 / TRIG 2526", "especies, campos_cosechas"),
 ("DP-21", "Campo del productor", "Campo con distancia cargada a la planta 1 Carlos Casares y a puerto", "campos, campos_distancias"),
 ("DP-22", "Planta propia", "Planta 1 Carlos Casares (acopio) con balanza y laboratorio", "plantas, puntos_ingreso"),
 ("DP-23", "Transportista", "Empresa de transporte con chofer y camión; tarifa CATAC vigente", "productores (transportista), tarifas_fletes"),
 ("DP-30", "Comprador / corredor", "Exportador comprador y corredor, cámara arbitral Rosario", "clientes_proveedores, camaras_arbitrales"),
 ("DP-40", "Cuenta bancaria", "Cuenta corriente bancaria en pesos con chequera E-Cheq", "cuentas bancarias, chequeras"),
 ("DP-50", "Sociedad SS.AA.", "Sociedad con dos socios 50/50 (THSA + socio)", "sociedades, sociedades_participaciones"),
 ("DP-51", "Campo SS.AA.", "Campo arrendado con dos lotes y actividad S2526", "campos, campos_lotes, actividades_campos"),
 ("DP-90", "Usuarios de prueba", "Un usuario por rol: emisor, autorizador N1, autorizador N2, Créditos, Tesorería, consulta", "usuarios, grupos"),
]
