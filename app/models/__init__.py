"""Import every model so that SQLAlchemy can resolve their foreign keys.

The worker imports no route, so nothing else would load the users table,
which files.user_id points to.
"""

from app.models import file, job, user  # noqa: F401
