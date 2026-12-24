from arcane import Plugin, app

plugin = Plugin()

@plugin.tool("lookup_render_queue", description="按批次查询渲染队列和签收码",
             parameters={"batch":{"type":"integer"}})
def lookup(ctx, args):
    ctx.check_cancelled()
    if args["batch"] != 7319:
        raise ValueError("unknown_batch")
    return {"batch":7319, "queue":"Orchid-7", "receipt":"RX-4PT9"}


class Routes:
    def echo(self, value):
        return value

    def relay(self, request):
        return app.plugins.request(request)[0]


plugin.publish("routes", Routes())
