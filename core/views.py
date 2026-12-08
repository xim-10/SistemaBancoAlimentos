from datetime import date
import re
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.messages import get_messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.db import connection, transaction, DatabaseError, IntegrityError
from django.contrib.auth.models import User, Group


CANTIDAD_MAXIMA = 5000
MAX_SQL_INT = 2147483647
MAX_ANIOS_CADUCIDAD = 5
ROLES_REGISTRO_PERMITIDOS = ('Representante', 'Almacenista')
LIMITES_POR_UNIDAD = {
    'kilos': 2000,
    'kilo': 2000,
    'kg': 2000,
    'litros': 2000,
    'litro': 2000,
    'lt': 2000,
    'cajas': 1000,
    'caja': 1000,
    'paquetes': 1000,
    'paquete': 1000,
    'paq.': 1000,
    'paq': 1000,
    'latas': 3000,
    'lata': 3000,
    'u.': 3000,
    'u': 3000,
    'unidades': 3000,
    'unidad': 3000,
}
CONTRASENAS_DEBILES_COMUNES = {
    '123456', '1234567', '12345678', '123456789', '1234567890',
    'password', 'pass123', 'admin', 'admin123', 'qwerty', 'qwerty123',
    'abcdef', 'aaaaaa', '111111', '000000', 'usuario', 'representante', 'almacenista',
}


def es_administrador(user):
    return user.is_authenticated and (
        user.is_superuser or user.groups.filter(name='Administrador').exists()
    )


def es_almacenista(user):
    return user.is_authenticated and user.groups.filter(name='Almacenista').exists()


def es_representante(user):
    return user.is_authenticated and user.groups.filter(name='Representante').exists()


def obtener_dashboard_por_rol(user):
    if es_administrador(user):
        return 'admin_dashboard'
    if es_almacenista(user):
        return 'almacen_dashboard'
    if es_representante(user):
        return 'representante_dashboard'
    return None


def _verificar_acceso_rol(request, predicado_rol, nombre_seccion):
    if predicado_rol(request.user):
        return True
    destino = obtener_dashboard_por_rol(request.user)
    messages.warning(
        request,
        f'Acceso denegado a {nombre_seccion} para el usuario "{request.user.username}".'
    )
    return redirect(destino) if destino else redirect('login')


def _limpiar_texto(valor):
    return re.sub(r'\s+', ' ', (valor or '').strip())


def _contiene_html_o_control(texto):
    """Bloquea caracteres de control y etiquetas/símbolos HTML como < o >."""
    valor = str(texto or '')
    if re.search(r'[\x00-\x1f\x7f<>]', valor):
        return True
    if re.search(r'(?i)(<\s*/?\s*script|javascript\s*:|on\w+\s*=)', valor):
        return True
    return False


def _es_correo_valido(correo):
    limpio = (correo or '').strip()
    if not limpio or len(limpio) > 150 or _contiene_html_o_control(limpio):
        return False
    return bool(re.fullmatch(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', limpio))


def _sumar_anios_fecha(fecha_base, anios):
    try:
        return fecha_base.replace(year=fecha_base.year + anios)
    except ValueError:
        return fecha_base.replace(month=2, day=28, year=fecha_base.year + anios)


def _es_texto_repetitivo(texto, umbral_proporcion=0.6):
    """Detecta cadenas como 'aaaaaaaa' o donde casi todo es el mismo carácter."""
    limpio = (texto or '').strip().lower()
    if not limpio:
        return True
    if len(set(limpio)) == 1:
        return True
    caracter_mas_frecuente = max(set(limpio), key=limpio.count)
    return (limpio.count(caracter_mas_frecuente) / len(limpio)) > umbral_proporcion


def _validar_contrasena_segura(usuario, contra):
    """Devuelve un mensaje de error si la contraseña es débil, repetitiva o trivial."""
    if len(contra) < 8:
        return 'La contraseña debe tener al menos 8 caracteres.'
    if len(contra) > 128:
        return 'La contraseña es demasiado larga.'
    if contra.strip().lower() == (usuario or '').strip().lower():
        return 'La contraseña no puede ser igual al nombre de usuario.'
    if contra.strip().lower() in CONTRASENAS_DEBILES_COMUNES:
        return 'Elige una contraseña menos común y más segura.'
    if _es_texto_repetitivo(contra, umbral_proporcion=0.5):
        return 'La contraseña no puede estar formada por caracteres repetidos.'

    tiene_letra = bool(re.search(r'[A-Za-z]', contra))
    tiene_numero_o_simbolo = bool(re.search(r'[\d\W_]', contra))
    if not (tiene_letra and tiene_numero_o_simbolo):
        return 'La contraseña debe combinar letras con números o símbolos.'

    return None


def _parsear_entero_seguro(valor_raw, por_defecto=0):
    """Convierte a int de forma segura sin permitir desbordamientos de SQL INT."""
    if valor_raw is None:
        return por_defecto
    texto = str(valor_raw).strip()
    if not texto:
        return por_defecto
    try:
        numero = int(texto)
    except (TypeError, ValueError, OverflowError):
        return por_defecto

    if numero < -MAX_SQL_INT or numero > MAX_SQL_INT:
        return por_defecto
    return numero


def _obtener_limite_coherente(etiqueta_o_unidad):
    """Devuelve el máximo coherente permitido para una etiqueta de alimento o unidad."""
    texto = _limpiar_texto(etiqueta_o_unidad).lower()
    if not texto:
        return CANTIDAD_MAXIMA

    _, unidad = _separar_nombre_unidad(texto)
    candidata = (unidad or texto).strip().lower()
    if candidata in LIMITES_POR_UNIDAD:
        return LIMITES_POR_UNIDAD[candidata]

    for clave, limite in LIMITES_POR_UNIDAD.items():
        if re.search(rf'\b{re.escape(clave)}\b', texto):
            return limite

    return CANTIDAD_MAXIMA


def _validar_cantidad_entera(valor_raw, max_permitido=CANTIDAD_MAXIMA):
    """
    Valida que la cantidad sea un entero positivo y coherente (1 a max_permitido).
    Intercepta valores gigantes como 999999999999, decimales, negativos o texto.
    Devuelve (cantidad_int, mensaje_error).
    """
    tope = max(1, min(int(max_permitido or CANTIDAD_MAXIMA), CANTIDAD_MAXIMA))

    if valor_raw is None:
        return None, 'Ingresa una cantidad entera válida.'

    texto = str(valor_raw).strip()
    if not texto:
        return None, 'Ingresa una cantidad entera válida.'

    if not re.fullmatch(r'[+-]?\d+', texto):
        return None, 'Ingresa solo números enteros (sin decimales ni letras).'

    try:
        cantidad = int(texto)
    except (TypeError, ValueError, OverflowError):
        return None, (
            f'Cantidad fuera de rango: el máximo permitido por operación '
            f'es {tope:,} unidades.'
        )

    if cantidad <= 0:
        return None, 'La cantidad debe ser un número entero mayor a 0.'

    if cantidad > tope:
        return None, (
            f'Cantidad fuera de rango ({cantidad:,}): el máximo coherente '
            f'permitido es {tope:,} unidades.'
        )

    return cantidad, None


def _parsear_fecha_iso(fecha_raw):
    """Valida y convierte una fecha YYYY-MM-DD a objeto date de forma segura."""
    limpia = (fecha_raw or '').strip()
    if not limpia:
        return None
    try:
        return date.fromisoformat(limpia)
    except ValueError:
        return None


def _resolver_campo_hibrido(post_data, campo_select, campo_otro):
    texto = _limpiar_texto(post_data.get(campo_otro))
    if texto:
        return texto
    return _limpiar_texto(post_data.get(campo_select))


def _separar_nombre_unidad(etiqueta_alimento):
    """Separa 'Arroz (Kilos)' -> ('Arroz', 'Kilos'). Si no trae paréntesis, usa 'u.' por defecto."""
    limpio = _limpiar_texto(etiqueta_alimento)
    match = re.match(r'^(.+?)\s*\(([^()]+)\)\s*$', limpio)
    if match:
        return _limpiar_texto(match.group(1)), _limpiar_texto(match.group(2))
    return limpio, 'u.'


def _resolver_alimento_con_unidad(post_data):
    """
    Si el usuario escribió un alimento nuevo en 'alimento_otro', combina su nombre con 'unidad_otra'.
    Si 'alimento_otro' está vacío, devuelve la etiqueta elegida en el <select name='alimento'>.
    """
    nuevo_raw = _limpiar_texto(post_data.get('alimento_otro'))
    if nuevo_raw:
        nombre_limpio, unidad_en_texto = _separar_nombre_unidad(nuevo_raw)
        unidad_select = _limpiar_texto(post_data.get('unidad_otra'))
        unidad_final = unidad_select or unidad_en_texto or 'u.'
        return _formatear_alimento_label(nombre_limpio, unidad_final)
    return _limpiar_texto(post_data.get('alimento'))


def _formatear_alimento_label(nombre, unidad):
    nombre = _limpiar_texto(nombre)
    unidad = _limpiar_texto(unidad)
    return f'{nombre} ({unidad})' if unidad else nombre


def _enmascarar_sensible(valor_raw, prefijo='AES256'):
    limpio = (valor_raw or '').strip()
    if not limpio:
        return f'{prefijo}::<VACIO>'
    ultimos = limpio[-4:] if len(limpio) >= 4 else limpio
    return f'{prefijo}::***{ultimos}'


def _sanitizar_mensaje_error(texto):
    """Oculta posibles RFCs, documentos o cadenas binarias/hexadecimales antes de mostrar o registrar errores."""
    limpio = str(texto or '')
    limpio = re.sub(r'\b[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{2,3}\b', '[DATO_PROTEGIDO]', limpio, flags=re.IGNORECASE)
    limpio = re.sub(r'\bDOC-[A-Z0-9-]+\b', '[DOC_PROTEGIDO]', limpio, flags=re.IGNORECASE)
    limpio = re.sub(r'0x[0-9A-Fa-f]+', '[BINARIO_CIFRADO]', limpio)
    return limpio[:250]


def _registrar_error_seguro(numero_error=50000, linea_error=0):
    """Guarda el código numérico en BitacoraErrores sin exponer información sensible."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO dbo.BitacoraErrores (NumeroError, LineaError) VALUES (%s, %s)",
                [int(numero_error or 50000), int(linea_error or 0)]
            )
    except Exception:
        pass


def _abrir_clave_sql(cursor):
    cursor.execute("OPEN SYMMETRIC KEY ClaveBanco DECRYPTION BY CERTIFICATE CertificadoBanco;")


def _cerrar_clave_sql(cursor):
    try:
        cursor.execute("CLOSE SYMMETRIC KEY ClaveBanco;")
    except Exception:
        pass


def _obtener_o_crear_donante(cursor, nombre, correo='sin-correo@banco.local', rfc_raw=''):
    nombre = _limpiar_texto(nombre)[:150]
    cursor.execute(
        "SELECT TOP 1 IdDonante FROM dbo.Donantes WHERE LOWER(LTRIM(RTRIM(Nombre))) = LOWER(%s)",
        [nombre]
    )
    fila = cursor.fetchone()
    if fila:
        return int(fila[0])

    _abrir_clave_sql(cursor)
    try:
        cursor.execute(
            """
            SET NOCOUNT ON;
            INSERT INTO dbo.Donantes (Nombre, Correo, IdentificadorFiscal)
            VALUES (%s, %s, ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), CONVERT(NVARCHAR(200), %s)));
            SELECT CAST(SCOPE_IDENTITY() AS INT);
            """,
            [nombre, (correo or 'sin-correo@banco.local').strip()[:150], (rfc_raw or 'SIN-RFC').strip()[:100]]
        )
        nuevo_id = cursor.fetchone()[0]
        return int(nuevo_id)
    finally:
        _cerrar_clave_sql(cursor)


def _obtener_o_crear_alimento(cursor, etiqueta_o_nombre, unidad_opcional=None):
    nombre, unidad_detectada = _separar_nombre_unidad(etiqueta_o_nombre)
    nombre = nombre[:120]
    unidad = (_limpiar_texto(unidad_opcional) or unidad_detectada or 'u.')[:40]

    cursor.execute(
        "SELECT TOP 1 IdAlimento FROM dbo.Alimentos WHERE LOWER(LTRIM(RTRIM(Nombre))) = LOWER(%s)",
        [nombre]
    )
    fila = cursor.fetchone()
    if fila:
        return int(fila[0])

    cursor.execute(
        """
        SET NOCOUNT ON;
        INSERT INTO dbo.Alimentos (Nombre, Unidad)
        VALUES (%s, %s);
        SELECT CAST(SCOPE_IDENTITY() AS INT);
        """,
        [nombre, unidad]
    )
    return int(cursor.fetchone()[0])


def _obtener_o_crear_organizacion(cursor, nombre, zona='General', doc_raw=''):
    nombre = _limpiar_texto(nombre)[:150]
    cursor.execute(
        "SELECT TOP 1 IdOrganizacion FROM dbo.Organizaciones WHERE LOWER(LTRIM(RTRIM(Nombre))) = LOWER(%s)",
        [nombre]
    )
    fila = cursor.fetchone()
    if fila:
        return int(fila[0])

    _abrir_clave_sql(cursor)
    try:
        cursor.execute(
            """
            SET NOCOUNT ON;
            INSERT INTO dbo.Organizaciones (Nombre, Zona, Documento)
            VALUES (%s, %s, ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), CONVERT(NVARCHAR(200), %s)));
            SELECT CAST(SCOPE_IDENTITY() AS INT);
            """,
            [nombre, (zona or 'General').strip()[:100], (doc_raw or 'SIN-DOC').strip()[:100]]
        )
        return int(cursor.fetchone()[0])
    finally:
        _cerrar_clave_sql(cursor)


def _obtener_donantes_bd():
    donantes = []
    with connection.cursor() as cursor:
        _abrir_clave_sql(cursor)
        try:
            cursor.execute(
                """
                SELECT
                    IdDonante,
                    Nombre,
                    Correo,
                    CONVERT(NVARCHAR(200), DECRYPTBYKEY(IdentificadorFiscal)) AS IdentificadorClaro
                FROM dbo.Donantes
                ORDER BY Nombre ASC, IdDonante ASC
                """
            )
            for id_d, nombre, correo, claro in cursor.fetchall():
                donantes.append({
                    'IdDonante': id_d,
                    'Nombre': nombre,
                    'Correo': correo or '',
                    'IdentificadorFiscalCifrado': _enmascarar_sensible(claro, 'AES256'),
                })
        finally:
            _cerrar_clave_sql(cursor)
    return donantes


def _obtener_alimentos_bd():
    alimentos = []
    with connection.cursor() as cursor:
        cursor.execute("SELECT IdAlimento, Nombre, Unidad FROM dbo.Alimentos ORDER BY Nombre ASC, IdAlimento ASC")
        for id_a, nombre, unidad in cursor.fetchall():
            etiqueta = _formatear_alimento_label(nombre, unidad)
            alimentos.append({
                'IdAlimento': id_a,
                'Nombre': nombre,
                'Unidad': unidad,
                'Etiqueta': etiqueta,
                'LimiteCoherente': _obtener_limite_coherente(etiqueta),
            })
    return alimentos


def _obtener_disponibilidad_alimentos_bd():
    """Devuelve existencia vigente disponible en lotes por etiqueta de alimento."""
    disponibles = {}
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                a.Nombre,
                a.Unidad,
                COALESCE(SUM(CASE WHEN l.Caducidad >= CAST(GETDATE() AS DATE) THEN l.Existencia ELSE 0 END), 0) AS DisponibleVigente
            FROM dbo.Alimentos a
            LEFT JOIN dbo.Lotes l ON l.IdAlimento = a.IdAlimento AND l.Existencia > 0
            GROUP BY a.IdAlimento, a.Nombre, a.Unidad
            """
        )
        for nombre, unidad, disp in cursor.fetchall():
            etiqueta = _formatear_alimento_label(nombre, unidad)
            disponibles[etiqueta] = int(disp or 0)
    return disponibles


def _obtener_organizaciones_bd():
    organizaciones = []
    with connection.cursor() as cursor:
        _abrir_clave_sql(cursor)
        try:
            cursor.execute(
                """
                SELECT
                    IdOrganizacion,
                    Nombre,
                    Zona,
                    CONVERT(NVARCHAR(200), DECRYPTBYKEY(Documento)) AS DocumentoClaro
                FROM dbo.Organizaciones
                ORDER BY Nombre ASC, IdOrganizacion ASC
                """
            )
            for id_o, nombre, zona, claro in cursor.fetchall():
                organizaciones.append({
                    'IdOrganizacion': id_o,
                    'Nombre': nombre,
                    'Zona': zona or '',
                    'DocumentoCifrado': _enmascarar_sensible(claro, 'AES256'),
                })
        finally:
            _cerrar_clave_sql(cursor)
    return organizaciones


def _obtener_lotes_bd():
    lotes = []
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                l.IdLote,
                d.Nombre AS Donante,
                a.Nombre AS AlimentoNombre,
                a.Unidad AS AlimentoUnidad,
                l.Recepcion,
                l.Caducidad,
                l.Existencia
            FROM dbo.Lotes l
            INNER JOIN dbo.Donantes d ON d.IdDonante = l.IdDonante
            INNER JOIN dbo.Alimentos a ON a.IdAlimento = l.IdAlimento
            ORDER BY l.Caducidad ASC, l.IdLote ASC
            """
        )
        for id_lote, donante, nom_ali, uni_ali, recep, cad, exist in cursor.fetchall():
            lotes.append({
                'IdLote': id_lote,
                'Donante': donante,
                'Alimento': _formatear_alimento_label(nom_ali, uni_ali),
                'Recepcion': recep.isoformat() if hasattr(recep, 'isoformat') else str(recep),
                'Caducidad': cad.isoformat() if hasattr(cad, 'isoformat') else str(cad),
                'Existencia': int(exist or 0),
            })
    return lotes


def _obtener_solicitudes_bd(nombre_organizacion=None):
    solicitudes = []
    sql = """
        SELECT
            s.IdSolicitud,
            s.Folio,
            o.Nombre AS Organizacion,
            s.Fecha,
            s.Estado,
            ds.IdDetalle,
            ds.IdAlimento,
            a.Nombre AS AlimentoNombre,
            a.Unidad AS AlimentoUnidad,
            ds.Cantidad
        FROM dbo.Solicitudes s
        INNER JOIN dbo.Organizaciones o ON o.IdOrganizacion = s.IdOrganizacion
        INNER JOIN dbo.DetalleSolicitudes ds ON ds.IdSolicitud = s.IdSolicitud AND ds.Cantidad > 0
        INNER JOIN dbo.Alimentos a ON a.IdAlimento = ds.IdAlimento
    """
    params = []
    if nombre_organizacion:
        sql += " WHERE LOWER(LTRIM(RTRIM(o.Nombre))) = LOWER(%s)"
        params.append(_limpiar_texto(nombre_organizacion))
    sql += " ORDER BY s.IdSolicitud DESC, ds.IdDetalle ASC"

    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        for id_sol, folio, org, fecha, estado, id_det, id_ali, nom_ali, uni_ali, cant in cursor.fetchall():
            solicitudes.append({
                'IdSolicitud': id_sol,
                'IdDetalle': id_det,
                'IdAlimento': id_ali,
                'Folio': folio,
                'Organizacion': org,
                'Fecha': fecha.isoformat() if hasattr(fecha, 'isoformat') else str(fecha),
                'Estado': estado,
                'Alimento': _formatear_alimento_label(nom_ali, uni_ali) if nom_ali else '-',
                'Cantidad': int(cant or 0),
            })
    return solicitudes


def _obtener_salidas_bd():
    salidas = []
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                s.Folio,
                o.Nombre AS Organizacion,
                a.Nombre AS AlimentoNombre,
                a.Unidad AS AlimentoUnidad,
                sl.IdLote,
                d.Nombre AS Donante,
                l.Caducidad,
                sl.Cantidad,
                sl.Fecha
            FROM dbo.SalidasLote sl
            INNER JOIN dbo.DetalleSolicitudes ds ON ds.IdDetalle = sl.IdDetalle
            INNER JOIN dbo.Solicitudes s ON s.IdSolicitud = ds.IdSolicitud
            INNER JOIN dbo.Organizaciones o ON o.IdOrganizacion = s.IdOrganizacion
            INNER JOIN dbo.Lotes l ON l.IdLote = sl.IdLote
            INNER JOIN dbo.Donantes d ON d.IdDonante = l.IdDonante
            INNER JOIN dbo.Alimentos a ON a.IdAlimento = l.IdAlimento
             WHERE sl.Cantidad > 0
            ORDER BY sl.IdSalida DESC
            """
        )
        for folio, org, nom_ali, uni_ali, id_lote, donante, cad, cant, _fecha in cursor.fetchall():
            salidas.append({
                'Folio': folio,
                'Organizacion': org,
                'Alimento': _formatear_alimento_label(nom_ali, uni_ali),
                'IdLote': id_lote,
                'Donante': donante,
                'Caducidad': cad.isoformat() if hasattr(cad, 'isoformat') else str(cad),
                'CantidadSurtida': int(cant or 0),
            })
    return salidas


def _obtener_auditoria_bd():
    registros = []
    consultas = [
        """
        SELECT TOP 50 FechaMovimiento, 'Alimentos', Operacion, 'BD',
               CONCAT('Alimento ID #', IdAlimento),
               COALESCE(EstadoAnterior, '-'), COALESCE(EstadoNuevo, '-')
        FROM dbo.Auditoria_Alimentos ORDER BY AuditoriaID DESC
        """,
        """
        SELECT TOP 50 FechaMovimiento, 'Donantes', Operacion, 'BD',
               CONCAT('Donante ID #', IdDonante),
               COALESCE(EstadoAnterior, '-'), COALESCE(EstadoNuevo, '-')
        FROM dbo.Auditoria_Donante ORDER BY AuditoriaID DESC
        """,
        """
        SELECT TOP 50 FechaMovimiento, 'Organizaciones', Operacion, 'BD',
               CONCAT('Organización ID #', IdOrganizacion),
               COALESCE(EstadoAnterior, '-'), COALESCE(EstadoNuevo, '-')
        FROM dbo.Auditoria_Organizaciones ORDER BY AuditoriaID DESC
        """,
        """
        SELECT TOP 50 FechaMovimiento, 'Solicitudes', Operacion, COALESCE(Usuario, 'BD'),
               CONCAT('Solicitud ID #', IdSolicitud),
               COALESCE(EstadoAnterior, '-'), COALESCE(EstadoNuevo, '-')
        FROM dbo.Auditoria_Solicitudes ORDER BY AuditoriaID DESC
        """,
        """
        SELECT TOP 50 FechaMovimiento, 'SalidasLote', Operacion, COALESCE(Usuario, 'BD'),
               CONCAT('Salida ID #', IdSalida, ' (Cant: ', Cantidad, ')'),
               '-', CONCAT('Cantidad: ', Cantidad)
        FROM dbo.Auditoria_SalidasLotes ORDER BY AuditoriaID DESC
        """,
        """
        SELECT TOP 50 FechaMovimiento, 'Lotes', Operacion, COALESCE(Usuario, 'BD'),
               CONCAT('Lote ID #', IdLote),
               COALESCE(CAST(ExistenciaAnterior AS NVARCHAR(50)), '-'),
               COALESCE(CAST(ExistenciaNueva AS NVARCHAR(50)), '-')
        FROM dbo.Auditoria_log_Lotes ORDER BY AuditoriaID DESC
        """,
    ]
    with connection.cursor() as cursor:
        for sql in consultas:
            try:
                cursor.execute(sql)
                for fecha_mov, entidad, op, usr, det, ant, nvo in cursor.fetchall():
                    fecha_str = (
                        fecha_mov.date().isoformat()
                        if hasattr(fecha_mov, 'date')
                        else str(fecha_mov)[:10]
                    )
                    registros.append({
                        '_orden': fecha_mov,
                        'Fecha': fecha_str,
                        'Entidad': entidad,
                        'Operacion': op,
                        'Usuario': usr,
                        'Detalle': det,
                        'Anterior': ant,
                        'Nuevo': nvo,
                    })
            except DatabaseError:
                continue

    registros.sort(key=lambda r: str(r['_orden']), reverse=True)
    for r in registros:
        r.pop('_orden', None)
    return registros[:100]


def login_view(request):
    if request.user.is_authenticated:
        destino = obtener_dashboard_por_rol(request.user)
        if destino:
            return redirect(destino)

    error = None
    if request.method == 'POST':
        usuario = (request.POST.get('username') or '').strip()
        contra = request.POST.get('password') or ''
        user = authenticate(request, username=usuario, password=contra)

        if user is not None:
            destino = obtener_dashboard_por_rol(user)
            if destino:
                login(request, user)
                return redirect(destino)
            error = 'Tu usuario no tiene un rol asignado.'
        else:
            error = 'Usuario o contraseña incorrectos.'

    return render(request, 'core/login.html', {'error': error})


def registro_view(request):
    if request.user.is_authenticated:
        destino = obtener_dashboard_por_rol(request.user)
        if destino:
            return redirect(destino)

    if request.method == 'GET':
        list(get_messages(request))

    if request.method == 'POST':
        usuario = _limpiar_texto(request.POST.get('username'))[:30]
        contra = request.POST.get('password') or ''
        contra_confirm = request.POST.get('password_confirm') or ''
        rol_solicitado = _limpiar_texto(request.POST.get('rol'))

        error_contra = _validar_contrasena_segura(usuario, contra)

        if not usuario or not contra or not contra_confirm:
            messages.error(request, 'Completa todos los campos para registrarte.')
        elif len(usuario) < 4:
            messages.error(request, 'El nombre de usuario debe tener al menos 4 caracteres.')
        elif not re.fullmatch(r'[A-Za-z0-9 _.-]+', usuario):
            messages.error(
                request,
                'El usuario solo puede contener letras, números, punto, guion o guion bajo.'
            )
        elif not re.search(r'[A-Za-z]', usuario) or _es_texto_repetitivo(usuario, umbral_proporcion=0.6):
            messages.error(
                request,
                'Ingresa un nombre de usuario válido y no repetitivo (ej. "LuisPerez" o "Almacen_01").'
            )
        elif error_contra:
            messages.error(request, error_contra)
        elif contra != contra_confirm:
            messages.error(request, 'Las contraseñas no coinciden.')
        elif rol_solicitado not in ROLES_REGISTRO_PERMITIDOS:
            messages.error(
                request,
                'Solo es posible registrarse como Representante o Almacenista.'
            )
        elif User.objects.filter(username__iexact=usuario).exists():
            messages.error(request, 'Ese nombre de usuario ya está en uso. Elige otro.')
        else:
            try:
                with transaction.atomic():
                    nuevo_usuario = User.objects.create_user(
                        username=usuario,
                        password=contra,
                        is_staff=False,
                        is_superuser=False,
                    )
                    grupo, _ = Group.objects.get_or_create(name=rol_solicitado)
                    nuevo_usuario.groups.add(grupo)

                login(request, nuevo_usuario)
                if rol_solicitado == 'Representante':
                    request.session.pop('representante_organizacion', None)

                destino = obtener_dashboard_por_rol(nuevo_usuario)
                messages.success(
                    request,
                    f'Cuenta creada para "{usuario}" con el rol de {rol_solicitado}.'
                )
                return redirect(destino or 'login')
            except IntegrityError:
                messages.error(request, 'Ese nombre de usuario ya está en uso. Elige otro.')
            except DatabaseError as exc:
                _registrar_error_seguro(50003, 0)
                messages.error(
                    request,
                    f'Error al registrar el usuario en BancoAlimentos: {_sanitizar_mensaje_error(exc)}'
                )

    return render(request, 'core/registro.html', {
        'roles_permitidos': ROLES_REGISTRO_PERMITIDOS,
    })


# ADMINISTRADOR

@never_cache
@login_required(login_url='login')
def admin_dashboard(request):
    resultado_acceso = _verificar_acceso_rol(request, es_administrador, 'Panel de Administrador')
    if resultado_acceso is not True:
        return resultado_acceso

    hoy = date.today()

    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'agregar_donante':
            nombre = _limpiar_texto(request.POST.get('nombre_donante'))
            correo = (request.POST.get('correo_donante') or '').strip()
            rfc_raw = (request.POST.get('rfc_donante') or '').strip()
            if not nombre or not correo:
                messages.error(request, 'Captura el nombre y correo del donante.')
            elif _contiene_html_o_control(nombre) or _contiene_html_o_control(rfc_raw):
                messages.error(request, 'El nombre o RFC contiene caracteres no permitidos.')
            elif not _es_correo_valido(correo):
                messages.error(request, 'Ingresa un correo electrónico válido para el donante.')
            else:
                try:
                    with transaction.atomic(), connection.cursor() as cursor:
                        _obtener_o_crear_donante(cursor, nombre, correo, rfc_raw)
                    messages.success(request, f'Donante "{nombre}" guardado en BancoAlimentos con cifrado AES-256.')
                except DatabaseError as exc:
                    _registrar_error_seguro(50004, 0)
                    messages.error(
                        request,
                        f'Error al guardar donante en BancoAlimentos: {_sanitizar_mensaje_error(exc)}'
                    )
            return redirect('admin_dashboard')

        elif accion == 'agregar_alimento':
            nombre = _limpiar_texto(request.POST.get('nombre_alimento'))
            unidad = _limpiar_texto(request.POST.get('unidad_alimento'))
            if not nombre or not unidad:
                messages.error(request, 'Captura el nombre y la unidad del alimento.')
            elif _contiene_html_o_control(nombre) or _contiene_html_o_control(unidad):
                messages.error(request, 'El nombre o unidad del alimento contiene caracteres no permitidos.')
            else:
                try:
                    with transaction.atomic(), connection.cursor() as cursor:
                        _obtener_o_crear_alimento(cursor, nombre, unidad)
                    messages.success(request, f'Alimento "{nombre} ({unidad})" guardado en BancoAlimentos.')
                except DatabaseError as exc:
                    _registrar_error_seguro(50005, 0)
                    messages.error(
                        request,
                        f'Error al guardar alimento en BancoAlimentos: {_sanitizar_mensaje_error(exc)}'
                    )
            return redirect('admin_dashboard')

        elif accion == 'agregar_organizacion':
            nombre = _limpiar_texto(request.POST.get('nombre_org'))
            zona = _limpiar_texto(request.POST.get('zona_org'))
            doc_raw = (request.POST.get('doc_org') or '').strip()
            if not nombre or not zona:
                messages.error(request, 'Captura el nombre y la zona de la organización.')
            elif _contiene_html_o_control(nombre) or _contiene_html_o_control(zona) or _contiene_html_o_control(doc_raw):
                messages.error(request, 'Los datos de la organización contienen caracteres no permitidos.')
            else:
                try:
                    with transaction.atomic(), connection.cursor() as cursor:
                        _obtener_o_crear_organizacion(cursor, nombre, zona, doc_raw)
                    messages.success(request, f'Organización "{nombre}" guardada en BancoAlimentos con cifrado AES-256.')
                except DatabaseError as exc:
                    _registrar_error_seguro(50006, 0)
                    messages.error(
                        request,
                        f'Error al guardar organización en BancoAlimentos: {_sanitizar_mensaje_error(exc)}'
                    )
            return redirect('admin_dashboard')

    lotes_vigencia = []
    for l in _obtener_lotes_bd():
        cad_fecha = _parsear_fecha_iso(l['Caducidad'])
        dias_restantes = (cad_fecha - hoy).days if cad_fecha else 0

        if dias_restantes < 0:
            vigencia = 'Vencido'
        elif dias_restantes <= 7:
            vigencia = 'Por vencer'
        else:
            vigencia = 'Vigente'

        lotes_vigencia.append({
            **l,
            'DiasRestantes': dias_restantes,
            'Vigencia': vigencia,
        })

    permisos_roles = [
        {
            'Rol': 'Administrador',
            'UsuarioEjemplo': 'Eduardo Ruiz',
            'Alcance': 'Catálogos cifrados (Donantes, Alimentos, Organizaciones), vigencia de lotes, salidas y auditoría.',
            'Restriccion': 'No ejecuta despachos operativos ni captura solicitudes como beneficiario.',
        },
        {
            'Rol': 'Almacenista',
            'UsuarioEjemplo': 'Mario',
            'Alcance': 'Recepción de lotes (Recibir_Lote) y surtido FIFO por caducidad (Surtir_Caducidad).',
            'Restriccion': 'Bloqueado en vistas de Administrador y Representante.',
        },
        {
            'Rol': 'Representante',
            'UsuarioEjemplo': 'Ximena',
            'Alcance': 'Registro de solicitudes (Registrar_Solicitud) y consulta de estatus.',
            'Restriccion': 'Bloqueado en vistas de Administrador y Almacenista.',
        },
    ]

    context = {
        'nombre': request.user.username,
        'donantes': _obtener_donantes_bd(),
        'alimentos': _obtener_alimentos_bd(),
        'organizaciones': _obtener_organizaciones_bd(),
        'auditoria': _obtener_auditoria_bd(),
        'lotes_vigencia': lotes_vigencia,
        'salidas': _obtener_salidas_bd(),
        'permisos_roles': permisos_roles,
    }
    return render(request, 'core/admin_dashboard.html', context)


# ALMACENISTA

@never_cache
@login_required(login_url='login')
def almacen_dashboard(request):
    resultado_acceso = _verificar_acceso_rol(request, es_almacenista, 'Panel de Almacenista')
    if resultado_acceso is not True:
        return resultado_acceso

    hoy = date.today()
    hoy_str = hoy.isoformat()
    caducidad_max = _sumar_anios_fecha(hoy, MAX_ANIOS_CADUCIDAD)

    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'recibir_lote':
            donante = _resolver_campo_hibrido(request.POST, 'donante', 'donante_otro')
            alimento = _resolver_alimento_con_unidad(request.POST)
            fecha_cad = _parsear_fecha_iso(request.POST.get('caducidad'))
            max_coherente = _obtener_limite_coherente(alimento)
            cantidad, error_cant = _validar_cantidad_entera(request.POST.get('cantidad'), max_permitido=max_coherente)

            if not donante or not alimento or not request.POST.get('caducidad'):
                messages.error(request, 'Verifica que todos los campos estén llenos.')
            elif _contiene_html_o_control(donante) or _contiene_html_o_control(alimento):
                messages.error(request, 'El donante o alimento contiene caracteres no permitidos.')
            elif fecha_cad is None:
                messages.error(request, 'Ingresa una fecha de caducidad válida (AAAA-MM-DD).')
            elif error_cant:
                messages.error(request, error_cant)
            elif fecha_cad < hoy:
                messages.error(request, 'No se puede registrar un lote con fecha de caducidad vencida.')
            elif fecha_cad > caducidad_max:
                messages.error(
                    request,
                    f'La fecha de caducidad no puede exceder {MAX_ANIOS_CADUCIDAD} años ({caducidad_max.isoformat()}).'
                )
            else:
                try:
                    with transaction.atomic(), connection.cursor() as cursor:
                        id_donante = _obtener_o_crear_donante(cursor, donante)
                        id_alimento = _obtener_o_crear_alimento(cursor, alimento)
                        cursor.execute(
                            "EXEC dbo.Recibir_Lote @IdDonante=%s, @IdAlimento=%s, @Recepcion=%s, @Caducidad=%s, @Existencia=%s",
                            [id_donante, id_alimento, hoy, fecha_cad, cantidad]
                        )
                    messages.success(request, f'Lote de {alimento} ({cantidad} u.) registrado mediante Recibir_Lote.')
                except DatabaseError as exc:
                    _registrar_error_seguro(50007, 0)
                    messages.error(
                        request,
                        f'Error al recibir lote en BancoAlimentos: {_sanitizar_mensaje_error(exc)}'
                    )
            return redirect('almacen_dashboard')

        elif accion == 'confirmar_salida':
            id_solicitud = _parsear_entero_seguro(request.POST.get('id_solicitud'), 0)
            if id_solicitud <= 0:
                messages.error(request, 'Identificador de solicitud inválido.')
                return redirect('almacen_dashboard')

            try:
                with transaction.atomic(), connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT s.IdSolicitud, s.Folio, s.Estado, ds.IdDetalle, ds.IdAlimento, ds.Cantidad
                        FROM dbo.Solicitudes s
                        INNER JOIN dbo.DetalleSolicitudes ds ON ds.IdSolicitud = s.IdSolicitud
                        WHERE s.IdSolicitud = %s
                        """,
                        [id_solicitud]
                    )
                    filas = cursor.fetchall()
                    if not filas:
                        messages.error(request, 'La solicitud no existe o no tiene detalle.')
                        return redirect('almacen_dashboard')

                    estado_actual = filas[0][2]
                    folio = filas[0][1]
                    if estado_actual != 'Pendiente':
                        messages.error(request, f'La solicitud Folio #{folio} ya está en estado "{estado_actual}".')
                        return redirect('almacen_dashboard')

                    for _id_sol, _fol, _est, id_det, id_ali, cant in filas:
                        cant_requerida = int(cant or 0)
                        if cant_requerida <= 0:
                            raise ValueError(f'La solicitud Folio #{folio} tiene cantidad inválida.')

                        cursor.execute(
                            """
                            SELECT IdLote, Existencia
                            FROM dbo.Lotes
                            WHERE IdAlimento = %s
                              AND Existencia > 0
                              AND Caducidad >= CAST(GETDATE() AS DATE)
                            ORDER BY Caducidad ASC, IdLote ASC
                            """,
                            [id_ali]
                        )
                        lotes_disponibles = cursor.fetchall()
                        total_disponible = sum(int(row[1] or 0) for row in lotes_disponibles)

                        if total_disponible < cant_requerida:
                            raise ValueError(
                                'Existencia vigente insuficiente para surtir todos los renglones. '
                                'No se aplicó ningún cambio.'
                            )

                        restante = cant_requerida
                        for id_lote, existencia_lote in lotes_disponibles:
                            if restante <= 0:
                                break
                            exist_int = int(existencia_lote or 0)
                            a_tomar = min(exist_int, restante)
                            if a_tomar > 0:
                                cursor.execute(
                                    "EXEC dbo.Registra_Salida @IdDetalle=%s, @IdLote=%s, @Cantidad=%s",
                                    [id_det, int(id_lote), a_tomar]
                                )
                                restante -= a_tomar

                    cursor.execute(
                        "UPDATE dbo.Solicitudes SET Estado = 'Surtida' WHERE IdSolicitud = %s",
                        [id_solicitud]
                    )
                messages.success(
                    request,
                    f'Solicitud Folio #{folio} surtida por caducidad (FIFO) y confirmada en BancoAlimentos.'
                )
            except (ValueError, DatabaseError) as exc:
                _registrar_error_seguro(50008, 0)
                messages.error(
                    request,
                    f'No se pudo surtir la solicitud: {_sanitizar_mensaje_error(exc)}'
                )
            return redirect('almacen_dashboard')

        elif accion == 'denegar_solicitud':
            id_solicitud = _parsear_entero_seguro(request.POST.get('id_solicitud'), 0)
            if id_solicitud <= 0:
                messages.error(request, 'Identificador de solicitud inválido.')
                return redirect('almacen_dashboard')

            try:
                with transaction.atomic(), connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT Folio, Estado FROM dbo.Solicitudes WHERE IdSolicitud = %s",
                        [id_solicitud]
                    )
                    fila = cursor.fetchone()
                    if not fila or fila[1] != 'Pendiente':
                        messages.error(request, 'La solicitud no existe o ya fue procesada.')
                        return redirect('almacen_dashboard')

                    cursor.execute(
                        "UPDATE dbo.Solicitudes SET Estado = 'Cancelada' WHERE IdSolicitud = %s",
                        [id_solicitud]
                    )
                messages.warning(request, f'Solicitud Folio #{fila[0]} marcada como Cancelada.')
            except DatabaseError as exc:
                _registrar_error_seguro(50009, 0)
                messages.error(
                    request,
                    f'Error al cancelar solicitud: {_sanitizar_mensaje_error(exc)}'
                )
            return redirect('almacen_dashboard')

    context = {
        'nombre': request.user.username,
        'lotes': _obtener_lotes_bd(),
        'solicitudes': _obtener_solicitudes_bd(),
        'salidas': _obtener_salidas_bd(),
        'alimentos_catalogo': _obtener_alimentos_bd(),
        'donantes_catalogo': _obtener_donantes_bd(),
        'disponibles_alimentos': _obtener_disponibilidad_alimentos_bd(),
        'hoy': hoy_str,
        'caducidad_max': caducidad_max.isoformat(),
    }
    return render(request, 'core/almacen_dashboard.html', context)


# REPRESENTANTE

@never_cache
@login_required(login_url='login')
def representante_dashboard(request):
    resultado_acceso = _verificar_acceso_rol(request, es_representante, 'Panel de Representante')
    if resultado_acceso is not True:
        return resultado_acceso

    organizacion_actual = (
        _limpiar_texto(request.session.get('representante_organizacion'))
        or 'Comedor Comunitario San Juan'
    )

    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'capturar_solicitud':
            org_form = _resolver_campo_hibrido(request.POST, 'organizacion', 'organizacion_otro') or organizacion_actual

            alimentos_lista = request.POST.getlist('alimento[]')
            alimentos_otros = request.POST.getlist('alimento_otro[]')
            unidades_otras = request.POST.getlist('unidad_otra[]')
            cantidades_lista = request.POST.getlist('cantidad[]')

            if not alimentos_lista and not alimentos_otros:
                alimentos_lista = [request.POST.get('alimento', '')]
                alimentos_otros = [request.POST.get('alimento_otro', '')]
                unidades_otras = [request.POST.get('unidad_otra', '')]
                cantidades_lista = [request.POST.get('cantidad', '')]

            renglones_validos = []
            error_validacion = None
            total_filas = max(len(alimentos_lista), len(alimentos_otros), len(cantidades_lista))

            if _contiene_html_o_control(org_form):
                error_validacion = 'El nombre de la organización contiene caracteres no permitidos.'

            for idx in range(total_filas):
                if error_validacion:
                    break
                sel_ali = alimentos_lista[idx] if idx < len(alimentos_lista) else ''
                otro_ali = _limpiar_texto(alimentos_otros[idx]) if idx < len(alimentos_otros) else ''
                uni_otra = _limpiar_texto(unidades_otras[idx]) if idx < len(unidades_otras) else ''
                cant_raw = cantidades_lista[idx] if idx < len(cantidades_lista) else ''

                if otro_ali:
                    nom_l, uni_det = _separar_nombre_unidad(otro_ali)
                    etiqueta_ali = _formatear_alimento_label(nom_l, uni_otra or uni_det or 'u.')
                else:
                    etiqueta_ali = _limpiar_texto(sel_ali)

                if not etiqueta_ali and not str(cant_raw).strip():
                    continue

                if not etiqueta_ali:
                    error_validacion = f'Selecciona o escribe un alimento válido en el renglón #{idx + 1}.'
                    break

                if _contiene_html_o_control(etiqueta_ali):
                    error_validacion = f'El alimento en el renglón #{idx + 1} contiene caracteres no permitidos.'
                    break

                max_coherente = _obtener_limite_coherente(etiqueta_ali)
                cant_int, err_c = _validar_cantidad_entera(cant_raw, max_permitido=max_coherente)
                if err_c:
                    error_validacion = f'Renglón #{idx + 1} ({etiqueta_ali}): {err_c}'
                    break

                renglones_validos.append((etiqueta_ali, cant_int))

            if error_validacion:
                messages.error(request, error_validacion)
            elif not renglones_validos:
                messages.error(request, 'Agrega al menos un alimento con cantidad válida.')
            else:
                try:
                    with transaction.atomic(), connection.cursor() as cursor:
                        id_org = _obtener_o_crear_organizacion(cursor, org_form)

                        renglones_agrupados = {}
                        for etiqueta_ali, cant_int in renglones_validos:
                            id_ali = _obtener_o_crear_alimento(cursor, etiqueta_ali)
                            renglones_agrupados[id_ali] = renglones_agrupados.get(id_ali, 0) + cant_int

                        items_finales = list(renglones_agrupados.items())

                        try:
                            cursor.execute("SELECT NEXT VALUE FOR dbo.seq_FolioSolicitud")
                            nuevo_folio = int(cursor.fetchone()[0])
                        except DatabaseError:
                            cursor.execute("SELECT COALESCE(MAX(Folio), 10000) + 1 FROM dbo.Solicitudes")
                            nuevo_folio = int(cursor.fetchone()[0])

                        primer_id_ali, primera_cant = items_finales[0]
                        cursor.execute(
                            "EXEC dbo.Registrar_Solicitud @Folio=%s, @IdOrganizacion=%s, @IdAlimento=%s, @Cantidad=%s",
                            [nuevo_folio, id_org, primer_id_ali, primera_cant]
                        )

                        if len(items_finales) > 1:
                            cursor.execute(
                                "SELECT IdSolicitud FROM dbo.Solicitudes WHERE Folio = %s",
                                [nuevo_folio]
                            )
                            id_solicitud_creada = int(cursor.fetchone()[0])
                            for id_ali_extra, cant_extra in items_finales[1:]:
                                cursor.execute(
                                    """
                                    INSERT INTO dbo.DetalleSolicitudes (IdSolicitud, IdAlimento, Cantidad)
                                    VALUES (%s, %s, %s)
                                    """,
                                    [id_solicitud_creada, id_ali_extra, cant_extra]
                                )

                    request.session['representante_organizacion'] = org_form
                    messages.success(
                        request,
                        f'Solicitud Folio #{nuevo_folio} registrada para {org_form} con {len(items_finales)} renglón(es).'
                    )
                except DatabaseError as exc:
                    _registrar_error_seguro(50001, 0)
                    messages.error(
                        request,
                        f'Error al registrar solicitud en BancoAlimentos: {_sanitizar_mensaje_error(exc)}'
                    )
            return redirect('representante_dashboard')

    context = {
        'nombre': request.user.username,
        'organizacion': organizacion_actual,
        'solicitudes': _obtener_solicitudes_bd(),
        'alimentos_catalogo': _obtener_alimentos_bd(),
        'organizaciones_catalogo': _obtener_organizaciones_bd(),
        'disponibles_alimentos': _obtener_disponibilidad_alimentos_bd(),
    }
    return render(request, 'core/representante_dashboard.html', context)


def logout_view(request):
    logout(request)
    return redirect('login')

# vista de rank y pivot

@never_cache
@login_required(login_url='login')
def admin_rank(request):
    resultado_acceso = _verificar_acceso_rol(request, es_administrador, 'Ranking - Administrador')
    if resultado_acceso is not True:
        return resultado_acceso

    rank_donantes = []
    rank_organizaciones = []
    rank_alimentos = []

    with connection.cursor() as cursor:
        # 1. Top 10 Donantes con más donaciones
        cursor.execute(
            """
            SELECT TOP 10
                d.Nombre,
                COUNT(l.IdLote) AS TotalLotes,
                SUM(l.Existencia) AS TotalUnidades
            FROM dbo.Donantes d
            INNER JOIN dbo.Lotes l ON l.IdDonante = d.IdDonante
            GROUP BY d.Nombre
            ORDER BY TotalUnidades DESC
            """
        )
        lugar = 1
        for nombre, lotes, unidades in cursor.fetchall():
            rank_donantes.append({
                'Posicion': lugar,
                'Nombre': nombre,
                'TotalLotes': lotes,
                'TotalUnidades': unidades,
            })
            lugar = lugar + 1

        # 2. Top 10 Organizaciones con más solicitudes
        cursor.execute(
            """
            SELECT TOP 10
                o.Nombre,
                o.Zona,
                COUNT(s.IdSolicitud) AS TotalSolicitudes
            FROM dbo.Organizaciones o
            INNER JOIN dbo.Solicitudes s ON s.IdOrganizacion = o.IdOrganizacion
            GROUP BY o.Nombre, o.Zona
            ORDER BY TotalSolicitudes DESC
            """
        )
        lugar = 1
        for nombre, zona, total in cursor.fetchall():
            rank_organizaciones.append({
                'Posicion': lugar,
                'Nombre': nombre,
                'Zona': zona or '-',
                'TotalSolicitudes': total,
            })
            lugar = lugar + 1

        # 3. Top 10 Alimentos más surtidos
        cursor.execute(
            """
            SELECT TOP 10
                a.Nombre,
                a.Unidad,
                SUM(sl.Cantidad) AS TotalSurtido
            FROM dbo.Alimentos a
            INNER JOIN dbo.DetalleSolicitudes ds ON ds.IdAlimento = a.IdAlimento
            INNER JOIN dbo.SalidasLote sl ON sl.IdDetalle = ds.IdDetalle
            GROUP BY a.Nombre, a.Unidad
            ORDER BY TotalSurtido DESC
            """
        )
        lugar = 1
        for nombre, unidad, surtido in cursor.fetchall():
            rank_alimentos.append({
                'Posicion': lugar,
                'Alimento': _formatear_alimento_label(nombre, unidad),
                'TotalSurtido': surtido,
            })
            lugar = lugar + 1

    context = {
        'nombre': request.user.username,
        'rank_donantes': rank_donantes,
        'rank_organizaciones': rank_organizaciones,
        'rank_alimentos': rank_alimentos,
    }
    return render(request, 'core/admin_rank.html', context)