package com.example.demo.compensation;

import org.springframework.stereotype.Component;

@Component
public class Inventory_DeductStockCompensation {

    /**
     * On Failure
     * Inventory_RestoreStock
     */
    public void compensateInventory_DeductStock() {
        // execute compensation steps
        // compensation action: Inventory_RestoreStock
        Inventory_RestoreStock();
    }
}
