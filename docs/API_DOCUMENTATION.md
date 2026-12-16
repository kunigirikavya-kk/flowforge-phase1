# API Documentation

OpenAPI documentation is available at `http://localhost:8000/docs`.

Authentication uses a short-lived bearer access token and an HTTP-only refresh cookie. Protected APIs require `Authorization: Bearer <access_token>`.

Key endpoint groups:
- `/api/v1/auth/*`
- `/api/v1/users/*`
- `/api/v1/organizations/*`
- `/api/v1/departments/*`
- `/api/v1/workflows/*`
- `/api/v1/executions/*`
- `/api/v1/tasks/*`
- `/api/v1/approvals/*`
- `/api/v1/notifications/*`
- `/api/v1/templates/*`
- `/api/v1/integrations/*`
- `/api/v1/analytics/*`
- `/api/v1/ai/*`
