import type { Plugin } from "../../../JavaScript/worker.mjs";

const plugin: Plugin = {
  id: "example.hello.ts",
  tools: {
    color_hex: {
      description: "Convert a 24-bit RGB integer to #RRGGBB.",
      schema: { type: "object", properties: { rgb: { type: "integer", minimum: 0, maximum: 16777215 } },
                required: ["rgb"], additionalProperties: false },
      async run(ctx, {rgb}) {
        await ctx.report(0, ctx.language.text("example.hello.ts.Convert"));
        ctx.signal.throwIfAborted();
        if (typeof rgb !== "number" || !Number.isInteger(rgb) || rgb < 0 || rgb > 0xffffff)
          throw Error(ctx.language.text("example.hello.ts.Invalid"));
        return {rgb, hex: "#" + rgb.toString(16).padStart(6, "0").toUpperCase()};
      }
    }
  }
};
export default plugin;
