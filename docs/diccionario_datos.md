# Diccionario de datos · SIGECAP-COBACH

Motor de base de datos: **mysql** · Generado automáticamente con `python manage.py diccionario_datos`.

Además de estas tablas, Django crea las suyas: `auth_user` (usuarios), `auth_group` (roles), `django_session` (sesiones) y otras internas.

## core_perfil

**Perfil de usuario.** Datos complementarios de cada usuario del sistema.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `usuario_id` | integer (FK → auth_user) | No | Sí | Usuario |
| `area` | varchar(150) | No | No | Área o departamento |
| `debe_cambiar_password` | bool | No | No | Debe cambiar su contraseña. Se pide al iniciar sesión por primera vez o después de que un administrador la restablece. |

## core_intentologin

**Intento de inicio de sesión.** Intentos de inicio de sesión, usados para bloquear ataques de fuerza bruta.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `usuario` | varchar(150) | No | No | Usuario |
| `ip` | char(39) | Sí | No | Ip |
| `exitoso` | bool | No | No | Exitoso |
| `fecha` | datetime(6) | No | No | Fecha |

## core_bitacora

**Registro de bitácora.** Registro de las operaciones realizadas por los usuarios (auditoría).

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `usuario_id` | integer (FK → auth_user) | Sí | No | Usuario |
| `accion` | varchar(60) | No | No | Accion |
| `modulo` | varchar(40) | No | No | Modulo |
| `descripcion` | varchar(300) | No | No | Descripcion |
| `ip` | char(39) | Sí | No | Ip |
| `fecha` | datetime(6) | No | No | Fecha |

## personal_coordinacionzona

**Coordinación de zona.** Catálogo de coordinaciones de zona del COBACH.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `clave` | varchar(20) | No | Sí | Clave |
| `nombre` | varchar(150) | No | Sí | Nombre |
| `sede` | varchar(120) | No | No | Sede |
| `activo` | bool | No | No | Activo |

## personal_centroeducativo

**Centro educativo.** Catálogo de planteles, CEMSaD y oficinas, cada uno ligado a una coordinación de zona.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `clave` | varchar(20) | No | Sí | Clave |
| `nombre` | varchar(150) | No | No | Nombre |
| `tipo` | varchar(15) | No | No | Tipo. Valores: `PLANTEL` Plantel, `CEMSAD` CEMSaD, `COORDINACION` Coordinación de zona, `OFICINAS` Oficinas centrales |
| `coordinacion_id` | bigint (FK → personal_coordinacionzona) | No | No | Coordinación de zona |
| `municipio` | varchar(100) | No | No | Municipio |
| `activo` | bool | No | No | Activo |

## personal_trabajador

**Trabajador.** Padrón del personal docente y administrativo, con su correo institucional.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `numero_empleado` | varchar(20) | No | Sí | Número de empleado |
| `nombre` | varchar(100) | No | No | Nombre(s) |
| `primer_apellido` | varchar(80) | No | No | Primer apellido |
| `segundo_apellido` | varchar(80) | No | No | Segundo apellido |
| `genero` | varchar(1) | No | No | Género. Valores: `H` Hombre, `M` Mujer |
| `tipo_personal` | varchar(15) | No | No | Tipo de personal. Valores: `DOCENTE` Docente, `ADMINISTRATIVO` Administrativo |
| `puesto` | varchar(120) | No | No | Puesto |
| `centro_id` | bigint (FK → personal_centroeducativo) | No | No | Centro educativo |
| `correo_personal` | varchar(254) | No | No | Correo personal |
| `telefono` | varchar(20) | No | No | Teléfono |
| `correo_institucional` | varchar(254) | Sí | Sí | Correo institucional. Se llena automáticamente cuando se atiende su solicitud de cuenta. |
| `activo` | bool | No | No | Activo |
| `creado` | datetime(6) | No | No | Creado |
| `actualizado` | datetime(6) | No | No | Actualizado |

## correos_solicitudcorreo

**Solicitud de correo.** Solicitudes de alta, reactivación, restablecimiento o baja de correos institucionales.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `folio` | varchar(20) | No | Sí | Folio |
| `trabajador_id` | bigint (FK → personal_trabajador) | No | No | Trabajador |
| `tipo` | varchar(15) | No | No | Tipo de solicitud. Valores: `ALTA` Creación de cuenta nueva, `REACTIVACION` Reactivación de cuenta, `RESTABLECER` Restablecimiento de contraseña, `BAJA` Baja de cuenta |
| `correo_propuesto` | varchar(254) | No | No | Correo propuesto |
| `solicitante` | varchar(150) | No | No | Quién solicita. Nombre o área que hace la solicitud (dirección del plantel, coordinación, etc.). |
| `oficio` | varchar(60) | No | No | Número de oficio |
| `fecha_solicitud` | date | No | No | Fecha solicitud |
| `estado` | varchar(12) | No | No | Estado. Valores: `PENDIENTE` Pendiente, `EN_PROCESO` En proceso, `ATENDIDA` Atendida, `CANCELADA` Cancelada |
| `correo_asignado` | varchar(254) | No | No | Correo asignado |
| `observaciones` | longtext | No | No | Observaciones |
| `fecha_atencion` | datetime(6) | Sí | No | Fecha atencion |
| `atendida_por_id` | integer (FK → auth_user) | Sí | No | Atendida por |
| `registrada_por_id` | integer (FK → auth_user) | Sí | No | Registrada por |
| `creada` | datetime(6) | No | No | Creada |
| `actualizada` | datetime(6) | No | No | Actualizada |

## correos_historialsolicitud

**Movimiento de solicitud.** Cada cambio de estado de una solicitud de correo (seguimiento).

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `solicitud_id` | bigint (FK → correos_solicitudcorreo) | No | No | Solicitud |
| `estado_anterior` | varchar(12) | No | No | Estado anterior. Valores: `PENDIENTE` Pendiente, `EN_PROCESO` En proceso, `ATENDIDA` Atendida, `CANCELADA` Cancelada |
| `estado_nuevo` | varchar(12) | No | No | Estado nuevo. Valores: `PENDIENTE` Pendiente, `EN_PROCESO` En proceso, `ATENDIDA` Atendida, `CANCELADA` Cancelada |
| `comentario` | longtext | No | No | Comentario |
| `usuario_id` | integer (FK → auth_user) | Sí | No | Usuario |
| `fecha` | datetime(6) | No | No | Fecha |

## capacitacion_curso

**Curso.** Cursos de capacitación con modalidad, fechas, horario, responsable e instructor.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `clave` | varchar(20) | No | Sí | Clave |
| `nombre` | varchar(200) | No | No | Nombre del curso |
| `objetivo` | longtext | No | No | Objetivo |
| `descripcion` | longtext | No | No | Descripción |
| `modalidad` | varchar(12) | No | No | Modalidad. Valores: `PRESENCIAL` Presencial, `EN_LINEA` En línea, `MIXTA` Mixta |
| `fecha_inicio` | date | No | No | Fecha inicio |
| `fecha_fin` | date | No | No | Fecha de término |
| `horario` | varchar(120) | No | No | Horario. Ej. Lunes a viernes de 10:00 a 12:00 h |
| `duracion_horas` | integer UNSIGNED | No | No | Duración (horas) |
| `sede` | varchar(200) | No | No | Sede o enlace. Lugar donde se imparte o enlace de la videollamada. |
| `responsable` | varchar(150) | No | No | Responsable. Persona o área responsable del curso. |
| `instructor` | varchar(150) | No | No | Instructor(a) |
| `cupo` | integer UNSIGNED | Sí | No | Cupo máximo. Vacío = sin límite. |
| `dirigido_a` | varchar(15) | No | No | Dirigido a. Valores: `TODOS` Todo el personal, `DOCENTE` Personal docente, `ADMINISTRATIVO` Personal administrativo |
| `asistencia_minima` | integer UNSIGNED | No | No | Asistencia mínima para acreditar (%) |
| `tipo_constancia` | varchar(15) | No | No | Tipo constancia. Valores: `ACREDITACION` Constancia de acreditación, `PARTICIPACION` Constancia de participación |
| `estado` | varchar(12) | No | No | Estado. Valores: `PROGRAMADO` Programado, `EN_CURSO` En curso, `CONCLUIDO` Concluido, `CANCELADO` Cancelado |
| `creado_por_id` | integer (FK → auth_user) | Sí | No | Creado por |
| `creado` | datetime(6) | No | No | Creado |
| `actualizado` | datetime(6) | No | No | Actualizado |

## capacitacion_sesion

**Sesión.** Días de sesión de un curso, para el control de asistencia.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `curso_id` | bigint (FK → capacitacion_curso) | No | No | Curso |
| `fecha` | date | No | No | Fecha |
| `tema` | varchar(200) | No | No | Tema |

Combinaciones únicas: (curso, fecha)

## capacitacion_inscripcion

**Inscripción.** Participantes inscritos en un curso.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `curso_id` | bigint (FK → capacitacion_curso) | No | No | Curso |
| `trabajador_id` | bigint (FK → personal_trabajador) | No | No | Trabajador |
| `estado` | varchar(10) | No | No | Estado. Valores: `INSCRITO` Inscrito, `BAJA` Baja |
| `fecha_inscripcion` | datetime(6) | No | No | Fecha inscripcion |
| `inscrito_por_id` | integer (FK → auth_user) | Sí | No | Inscrito por |

Combinaciones únicas: (curso, trabajador)

## capacitacion_asistencia

**Asistencia.** Asistencia de cada participante en cada sesión.

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `sesion_id` | bigint (FK → capacitacion_sesion) | No | No | Sesion |
| `inscripcion_id` | bigint (FK → capacitacion_inscripcion) | No | No | Inscripcion |
| `presente` | bool | No | No | Presente |
| `registrado_por_id` | integer (FK → auth_user) | Sí | No | Registrado por |
| `registrado` | datetime(6) | No | No | Registrado |

Combinaciones únicas: (sesion, inscripcion)

## capacitacion_constancia

**Constancia.** Constancias emitidas con folio único y código de verificación (QR).

| Campo | Tipo | Nulo | Único | Descripción |
|---|---|---|---|---|
| `id` | bigint AUTO_INCREMENT | No | Sí | Identificador (llave primaria) |
| `folio` | varchar(30) | No | Sí | Folio |
| `codigo_verificacion` | uuid | No | Sí | Codigo verificacion |
| `inscripcion_id` | bigint (FK → capacitacion_inscripcion) | No | Sí | Inscripcion |
| `tipo` | varchar(15) | No | No | Tipo. Valores: `ACREDITACION` Constancia de acreditación, `PARTICIPACION` Constancia de participación |
| `nombre_participante` | varchar(250) | No | No | Nombre participante |
| `nombre_curso` | varchar(200) | No | No | Nombre curso |
| `duracion_horas` | integer UNSIGNED | No | No | Duracion horas |
| `periodo` | varchar(60) | No | No | Periodo |
| `modalidad` | varchar(30) | No | No | Modalidad |
| `porcentaje_asistencia` | integer UNSIGNED | No | No | Porcentaje asistencia |
| `emitida` | datetime(6) | No | No | Emitida |
| `emitida_por_id` | integer (FK → auth_user) | Sí | No | Emitida por |
| `vigente` | bool | No | No | Vigente. Una constancia cancelada aparece como no válida al verificarla. |
| `motivo_cancelacion` | varchar(250) | No | No | Motivo cancelacion |
