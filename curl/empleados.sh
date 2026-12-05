# Comandos curl de la API de empleados y contratos (API en http://127.0.0.1:8000)
# Selecciona una linea y ejecutala en el terminal. Cambia el id (1) segun el empleado.

# Crear empleado
curl -X POST http://127.0.0.1:8000/empleados -H "Content-Type: application/json" -d '{"nombre":"Ana Lopez","email":"ana.lopez@empresa.com","cargo":"desarrollador"}'
curl -X POST http://127.0.0.1:8000/empleados -H "Content-Type: application/json" -d '{"nombre":"Luis Perez","email":"luis.perez@empresa.com","cargo":"manager","activo":true}'

# Crear empleado con email invalido (espera 422)
curl -X POST http://127.0.0.1:8000/empleados -H "Content-Type: application/json" -d '{"nombre":"Ana Lopez","email":"no-es-un-email","cargo":"analista"}'

# Crear empleado con cargo no permitido (espera 422)
curl -X POST http://127.0.0.1:8000/empleados -H "Content-Type: application/json" -d '{"nombre":"Ana Lopez","email":"ana2@empresa.com","cargo":"director"}'

# Crear empleado con email repetido (espera 409 "Ya existe un empleado con ese email"; ejecutar dos veces)
curl -X POST http://127.0.0.1:8000/empleados -H "Content-Type: application/json" -d '{"nombre":"Ana Lopez","email":"ana.lopez@empresa.com","cargo":"desarrollador"}'

# Crear empleado con cuerpo que no es JSON valido (espera 422)
curl -X POST http://127.0.0.1:8000/empleados -H "Content-Type: application/json" -d '{nombre'

# Crear empleado con JSON que no es un objeto (espera 422, nunca 500)
curl -X POST http://127.0.0.1:8000/empleados -H "Content-Type: application/json" -d '[1, 2]'

# Listar todos
curl http://127.0.0.1:8000/empleados

# Listar por cargo
curl "http://127.0.0.1:8000/empleados?cargo=desarrollador"

# Listar activos / inactivos
curl "http://127.0.0.1:8000/empleados?activo=true"
curl "http://127.0.0.1:8000/empleados?activo=false"

# Listar por cargo y activo
curl "http://127.0.0.1:8000/empleados?cargo=manager&activo=true"

# Obtener un empleado
curl http://127.0.0.1:8000/empleados/1

# Obtener un empleado que no existe (espera 404)
curl http://127.0.0.1:8000/empleados/999

# Actualizar un empleado
curl -X PUT http://127.0.0.1:8000/empleados/1 -H "Content-Type: application/json" -d '{"nombre":"Ana Lopez Ruiz","email":"ana.lopez@empresa.com","cargo":"manager","activo":true}'

# Actualizar un empleado con cargo no permitido (espera 422)
curl -X PUT http://127.0.0.1:8000/empleados/1 -H "Content-Type: application/json" -d '{"nombre":"Ana Lopez","email":"ana.lopez@empresa.com","cargo":"director","activo":true}'

# Actualizar un empleado que no existe (espera 404)
curl -X PUT http://127.0.0.1:8000/empleados/999 -H "Content-Type: application/json" -d '{"nombre":"Ana Lopez","email":"ana.lopez@empresa.com","cargo":"analista","activo":true}'

# Baja logica (activo=false; ejecutar dos veces es idempotente)
curl -X DELETE http://127.0.0.1:8000/empleados/1

# Baja de un empleado que no existe (espera 404)
curl -X DELETE http://127.0.0.1:8000/empleados/999

# Registrar un contrato (fecha_fin opcional)
curl -X POST http://127.0.0.1:8000/empleados/1/contratos -H "Content-Type: application/json" -d '{"fecha_inicio":"2024-01-01","fecha_fin":"2024-12-31","salario_anual":32000,"tipo":"temporal"}'
curl -X POST http://127.0.0.1:8000/empleados/1/contratos -H "Content-Type: application/json" -d '{"fecha_inicio":"2025-01-01","salario_anual":45000.5,"tipo":"indefinido"}'

# Registrar un contrato con fecha_fin anterior a fecha_inicio (espera 422)
curl -X POST http://127.0.0.1:8000/empleados/1/contratos -H "Content-Type: application/json" -d '{"fecha_inicio":"2025-01-01","fecha_fin":"2024-01-01","salario_anual":30000,"tipo":"temporal"}'

# Registrar un contrato con salario cero o tipo no permitido (espera 422)
curl -X POST http://127.0.0.1:8000/empleados/1/contratos -H "Content-Type: application/json" -d '{"fecha_inicio":"2025-01-01","salario_anual":0,"tipo":"indefinido"}'
curl -X POST http://127.0.0.1:8000/empleados/1/contratos -H "Content-Type: application/json" -d '{"fecha_inicio":"2025-01-01","salario_anual":30000,"tipo":"becario"}'

# Registrar un contrato para un empleado que no existe (espera 404)
curl -X POST http://127.0.0.1:8000/empleados/999/contratos -H "Content-Type: application/json" -d '{"fecha_inicio":"2025-01-01","salario_anual":30000,"tipo":"indefinido"}'

# Listar contratos de un empleado
curl http://127.0.0.1:8000/empleados/1/contratos

# Listar solo contratos vencidos / no vencidos
curl "http://127.0.0.1:8000/empleados/1/contratos?vencidos=true"
curl "http://127.0.0.1:8000/empleados/1/contratos?vencidos=false"

# Listar contratos de un empleado que no existe (espera 404)
curl http://127.0.0.1:8000/empleados/999/contratos
