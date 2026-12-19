# Manual de usuario · SIGECAP-COBACH

Este manual explica cómo usar el sistema día a día. Lo que puedes hacer depende de tu rol:

| Acción | Consulta | Operador | Administrador |
|---|:-:|:-:|:-:|
| Ver padrón, solicitudes, cursos, constancias y reportes | ✔ | ✔ | ✔ |
| Exportar a Excel y PDF, descargar constancias | ✔ | ✔ | ✔ |
| Registrar y editar personal, solicitudes, cursos, inscripciones y asistencia; emitir constancias | | ✔ | ✔ |
| Cancelar constancias; editar centros y zonas | | | ✔ |
| Usuarios del sistema, bitácora y respaldos | | | ✔ |

## 1. Entrar al sistema

1. Abre la dirección del sistema y escribe tu **usuario** y **contraseña**.
2. La primera vez el sistema te pedirá **cambiar la contraseña** (mínimo 8 caracteres, que no sea solo números ni se parezca a tu usuario).
3. Después de **5 intentos fallidos** la cuenta se bloquea 15 minutos.
4. Si no usas el sistema durante **60 minutos**, la sesión se cierra sola.
5. Para salir usa tu nombre (arriba a la derecha) → **Cerrar sesión**.

## 2. Panel principal

Muestra el total de personal, cuántos tienen correo institucional, las solicitudes por atender, las constancias emitidas, las últimas solicitudes y los cursos próximos. Los recuadros llevan a cada módulo.

## 3. Padrón de personal

Menú **Padrón de personal**.

- **Buscar y filtrar:** por nombre, número de empleado, coordinación de zona, centro, género, tipo de personal, con o sin correo, y activos o inactivos.
- **Registrar personal:** botón *Registrar personal*. El número de empleado no puede repetirse, y tampoco el mismo nombre en el mismo centro.
- **Ficha del trabajador:** al dar clic en el nombre verás sus datos, sus solicitudes de correo y su historial de capacitación con sus constancias.
- **Importar desde Excel:** botón *Importar Excel* → *Descargar plantilla* → llénala (una fila por trabajador; la hoja *Centros* trae las claves válidas) → súbela. Si el número de empleado ya existe, se actualizan sus datos. Las filas con error se muestran al final y no se guardan.
- **Exportar:** botones *Excel* y *PDF*. Se exporta lo que estás viendo con los filtros aplicados.

## 4. Solicitudes de correo institucional

Menú **Solicitudes de correo**.

### Registrar una solicitud
1. *Nueva solicitud* (o desde la ficha del trabajador → *Solicitud de correo*).
2. Elige al trabajador y el **tipo**: creación de cuenta nueva, reactivación, restablecimiento de contraseña o baja.
3. Para altas, el sistema **sugiere el correo** con el formato `nombre.apellido@cobach.edu.mx` sin repetir uno existente. Puedes cambiarlo.
4. Escribe quién solicita y, si hay, el número de oficio. Guarda. El folio (`SOL-2026-00001`) se asigna solo.

El sistema no permite dos solicitudes abiertas del mismo tipo para la misma persona, ni un alta si ya tiene correo.

### Dar seguimiento
Abre la solicitud y en **Cambiar estado** elige el nuevo estado y un comentario:

```
Pendiente → En proceso → Atendida
     └──────→ Cancelada → (se puede reabrir como Pendiente)
```

- Al marcar **Atendida** un alta o una reactivación, el correo asignado queda registrado en el padrón del trabajador.
- Al marcar **Atendida** una baja, se quita el correo del padrón.
- Cada cambio queda en el **Historial de seguimiento** con fecha y usuario.

## 5. Cursos de capacitación

Menú **Cursos y asistencia**.

### Crear un curso
*Nuevo curso* → nombre, objetivo, modalidad (presencial, en línea o mixta), fechas, horario, horas, sede o enlace, responsable, instructor, cupo, a quién va dirigido, **asistencia mínima para acreditar** (80 % por defecto) y tipo de constancia. Al guardar se crean sesiones de lunes a viernes dentro del periodo.

### Inscribir participantes
Pestaña **Inscribir participantes** → busca por nombre o filtra por zona/centro (vacío = todos) → marca las casillas → *Inscribir seleccionados*. Se respeta el cupo y a quién va dirigido el curso. En la pestaña de participantes puedes dar de **baja** o **reactivar** a alguien (no si ya tiene constancia).

### Pasar lista
Pestaña **Sesiones y asistencia**:
- Arriba puedes **generar** sesiones por días de la semana o **agregar** una sesión en una fecha.
- En la tabla marca quién asistió a cada sesión. El ícono ✓✓ de la columna marca o desmarca a todos. Pulsa **Guardar asistencia**.
- La última columna muestra el porcentaje: en verde quien ya cumple el mínimo.
- *Formato de firmas* genera un PDF para recabar firmas en papel.

### Listas
En la pestaña de participantes: *Lista Excel* / *Lista PDF* con asistencia, acreditación y folio de constancia.

## 6. Constancias

1. En el curso, cuando hay participantes que cumplen la asistencia mínima aparece el botón **Emitir N constancia(s)**.
2. Cada constancia recibe un **folio único** (`COBACH-DTEPD-2026-00001`) y un **código QR**.
3. Descárgalas una por una (ícono junto al folio) o todas juntas con *Todas las constancias*.
4. Menú **Constancias**: búsqueda por folio, nombre, curso o número de empleado, para ver, descargar o abrir su verificación.
5. **Cancelar** (solo Administrador): si una constancia tiene un error, cancélala indicando el motivo. Ya no será válida y el folio no se reutiliza.

### Verificación pública
Cualquier persona puede comprobar una constancia **sin iniciar sesión**: escaneando el QR o entrando a `/verificar/` y escribiendo el folio. El sistema muestra si es válida, cancelada o inexistente.

## 7. Reportes y estadísticas

Menú **Reportes y estadísticas**.

1. Filtra por **coordinación de zona** y por **año** (el año aplica a capacitación y solicitudes).
2. Los recuadros muestran personal activo, % con correo, sin correo y % capacitado (con constancia vigente).
3. Elige la pestaña del reporte:
   - Reporte general de personal registrado
   - Personal por centro educativo
   - Personal por coordinación de zona
   - Estadísticas por género
   - Personal por tipo (docente/administrativo)
   - Solicitudes de correo por estado
   - Participación en cursos (inscritos, asistentes, acreditados, constancias)
4. Cada reporte se descarga en **Excel** o **PDF**. *Todos los reportes en un Excel* genera un libro con una hoja por reporte.

## 8. Centros y zonas

Menú **Centros y zonas**: consulta de coordinaciones de zona y centros educativos con su número de personal. El Administrador puede agregarlos, editarlos o desactivarlos.

## Preguntas frecuentes

- **No aparece un trabajador al hacer una solicitud o inscribir.** Revisa que esté registrado y **activo** en el padrón.
- **No me deja emitir la constancia.** El participante no cumple la asistencia mínima del curso, o ya tiene constancia.
- **No veo el botón para editar.** Tu rol es *Consulta*; pide al administrador otro rol si lo necesitas.
- **Olvidé mi contraseña.** El administrador puede asignarte una nueva desde *Usuarios del sistema*; tendrás que cambiarla al entrar.
