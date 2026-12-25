import type { Plugin } from "../../JavaScript/worker.mjs";

let progress:string;
const plugin:Plugin = {
  id:"example.routes.ts",
  onLanguageChanged(state) {
    progress = state.text("example.routes.ts.Lookup");
  },
  tools:{lookup_render_queue:{
    description:"按批次查询渲染队列和签收码",
    schema:{type:"object",properties:{batch:{type:"integer"}},required:["batch"],additionalProperties:false},
    async run(ctx,{batch}) {
      await ctx.report(0,progress);
      ctx.signal.throwIfAborted();
      if (batch !== 7319) throw Error(ctx.language.text("example.routes.ts.Missing"));
      return {batch,queue:"Orchid-7",receipt:"RX-4PT9"};
    }
  }},
  objects:{roots:{routes:{type:"Routes",version:1}},
    types:{Routes:{members:{echo:{kind:"method"},relay:{kind:"method"}}}}},
  async object(ctx,request,bytes) {
    if (request.op === "finish") return {value:null};
    const value = (request.args as unknown[])[0];
    if (request.member === "relay") return await ctx.call(value,bytes);
    if (request.member !== "echo") throw Error("unknown_method");
    return {value,bytes};
  }
};
export default plugin;
