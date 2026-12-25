from arcane import Language, Plugin, app

plugin = Plugin()


@plugin.on_language_changed
def translate(state: Language):
    # Keep the progress label immutable for concurrent tool callbacks.
    global progress
    progress = state.text("example.routes.python.Lookup")


@plugin.tool("lookup_render_queue", description="按批次查询渲染队列和签收码",
             parameters={"batch":{"type":"integer"}})
def lookup(ctx, args):
    ctx.check_cancelled()
    ctx.report(0, progress)
    if args["batch"] != 7319:
        raise ValueError(plugin.language.text("example.routes.python.Missing"))
    return {"batch":7319, "queue":"Orchid-7", "receipt":"RX-4PT9"}


class Routes:
    def echo(self, value):
        return value

    def relay(self, request):
        return app.plugins.request(request)[0]


plugin.publish("routes", Routes())
