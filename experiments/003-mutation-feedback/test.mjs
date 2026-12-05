import test from "node:test";
import {quote} from "./fee.mjs";
import {suite} from "./suite.mjs";
test(process.env.LAB_MODE||"example",()=>suite(quote,process.env.LAB_MODE||"example"));

