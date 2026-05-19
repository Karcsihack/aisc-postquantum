$texts = @{
    'Contrato_Acero_Q1'     = 'Acuerdo con SiderTech S.A. para suministro de 500 toneladas de acero laminado a 850 EUR por tonelada. Responsable Juan Perez DNI 12345678Z IBAN ES9121000418450200051332 tarjeta 4539148803436467.'
    'Factura_INV-2026-0044' = 'Factura por servicios de consultoria de transformacion digital. Importe a pagar 152430.75 EUR antes del viernes. Cuenta destino IBAN ES7600810543210123456789 contacto maria.lopez@empresa.com.'
    'Auditoria_2026'        = 'Auditoria externa identifico tres riesgos: controles de acceso ERP insuficientes ausencia de cifrado en reposo en la base secundaria y registros incompletos en tesoreria. Plan de remediacion 90 dias.'
    'Inversion_PQC'         = 'Propuesta de inversion 480000 USD para implementar criptografia post-cuantica en mensajeria corporativa. Retorno esperado 18 por ciento anual durante 5 anios.'
    'Politica_RRHH'         = 'Actualizacion de la politica de teletrabajo hasta 3 dias remotos por semana registro de jornada obligatorio y reembolso de equipamiento.'
    'Alerta_Antifraude'     = 'Alerta de transaccion inusual transferencia de 27500 EUR al beneficiario X-Industries. DNI del autorizador 87654321X. Requiere validacion inmediata del CISO.'
    'Contrato_Confidencial' = 'CONTRATO CONFIDENCIAL: El Sr. Juan Perez de la empresa TechSA en Madrid acuerda pagar 50000 EUR antes del viernes por los servicios de consultoria.'
}
foreach ($k in $texts.Keys) {
    $body = @{label = $k; text = $texts[$k] } | ConvertTo-Json -Compress
    try {
        $r = Invoke-RestMethod -Uri 'http://127.0.0.1:5050/api/ingest' -Method POST -ContentType 'application/json' -Body $body
        "OK #$($r.id) $($r.label) sim=$($r.similarity) $($r.original_bytes)B->$($r.seed_bytes)B [$($r.decision)]"
    }
    catch { "ERR $k : $($_.Exception.Message)" }
}
"---STATE---"
(Invoke-RestMethod -Uri 'http://127.0.0.1:5050/api/state') | ConvertTo-Json -Depth 4
