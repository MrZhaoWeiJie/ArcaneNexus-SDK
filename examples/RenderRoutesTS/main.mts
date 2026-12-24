import type { Plugin } from "../../JavaScript/worker.mjs";

const plugin:Plugin = {
  id:"example.routes.ts",
  tools:{lookup_render_queue:{
    description:"按批次查询渲染队列和签收码",
    schema:{type:"object",properties:{batch:{type:"integer"}},required:["batch"],additionalProperties:false},
    async run(ctx,{batch}) {
      await ctx.report(0,"正在查找");
      ctx.signal.throwIfAborted();
      if (batch !== 7319) throw Error("未找到批次");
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
