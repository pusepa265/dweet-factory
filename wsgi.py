from werkzeug.middleware.dispatcher import DispatcherMiddleware
from store_app import app as store_app
from admin_app import app as admin_app

application = DispatcherMiddleware(store_app, {
    "/admin": admin_app,
})
