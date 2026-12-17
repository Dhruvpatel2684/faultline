`timescale 1ns/1ps
`default_nettype none

module fifo #(
    parameter integer DEPTH = 4
) (
    input  wire       clk,
    input  wire       rst,
    input  wire       in_valid,
    output wire       in_ready,
    input  wire [7:0] in_data,
    output wire       out_valid,
    input  wire       out_ready,
    output wire [7:0] out_data
);
    localparam integer PTR_BITS = $clog2(DEPTH);
    reg [7:0] mem [0:DEPTH-1];
    reg [PTR_BITS-1:0] rd_ptr, wr_ptr;
    reg [$clog2(DEPTH+1)-1:0] count;

    assign out_valid = !rst && count != 0;
    assign out_data = mem[rd_ptr];
    wire pop = out_valid && out_ready;
    assign in_ready = !rst && (count < DEPTH || pop);
    wire push = in_valid && in_ready;

    function automatic [PTR_BITS-1:0] advance(input [PTR_BITS-1:0] ptr);
        advance = (ptr == DEPTH-1) ? 0 : ptr + 1'b1;
    endfunction

    always @(posedge clk) begin
        if (rst) begin
            rd_ptr <= 0;
            wr_ptr <= 0;
            count <= 0;
        end else begin
            if (push) begin
                mem[wr_ptr] <= in_data;
                if (count < DEPTH)
                    wr_ptr <= advance(wr_ptr);
            end
            if (pop)
                rd_ptr <= advance(rd_ptr);
            case ({push, pop})
                2'b10: count <= count + 1'b1;
                2'b01: count <= count - 1'b1;
                default: count <= count;
            endcase
        end
    end
endmodule

`default_nettype wire
