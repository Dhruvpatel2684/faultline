`timescale 1ns/1ps
`default_nettype none

// Each row is one cycle. The independent queue in check.py supplies both
// stimulus and expected outputs, without consulting any DUT handshake.
module tb;
    parameter integer DEPTH = 4;
    reg clk = 0;
    reg rst, in_valid, out_ready;
    reg [7:0] in_data;
    wire in_ready, out_valid;
    wire [7:0] out_data;
    reg exp_ready, exp_valid;
    reg [7:0] exp_data;
    integer vectors, fields, n, i;

`ifdef NETLIST
    fifo dut (.*);
`else
    fifo #(.DEPTH(DEPTH)) dut (.*);
`endif

    initial begin
        if ($test$plusargs("waves")) begin
            $dumpfile("fifo.vcd");
            $dumpvars(0, tb);
        end
        vectors = $fopen("cycles.txt", "r");
        if (!vectors || !$value$plusargs("cycles=%d", n) || n < 1)
            $fatal(1, "Missing vectors or cycle count");
        for (i = 1; i <= n; i = i + 1) begin
            fields = $fscanf(vectors, "%b %b %b %h %b %b %h",
                             rst, in_valid, out_ready, in_data,
                             exp_ready, exp_valid, exp_data);
            if (fields != 7)
                $fatal(1, "Bad stimulus row %0d", i);
            // Sample stable pre-edge values, including the old head on exchange.
            #4;
            if (in_ready !== exp_ready)
                $fatal(1, "cycle=%0d in_ready expected=%b got=%b", i, exp_ready, in_ready);
            if (out_valid !== exp_valid)
                $fatal(1, "cycle=%0d out_valid expected=%b got=%b", i, exp_valid, out_valid);
            if (exp_valid && out_data !== exp_data)
                $fatal(1, "cycle=%0d out_data expected=%02h got=%02h", i, exp_data, out_data);
            #1 clk = 1;
            #5 clk = 0;
        end
        $fclose(vectors);
        $display("PASS depth=%0d cycles=%0d", DEPTH, n);
        $finish(0);
    end
endmodule

`default_nettype wire
