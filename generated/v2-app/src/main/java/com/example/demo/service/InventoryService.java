package com.example.demo.service;

import com.example.demo.domain.Inventory;
import com.example.demo.domain.OrderItem;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {

    /**
     * Preconditions
     * stock.availableQty >= orderItem.quantity
     */
    /**
     * Postconditions
     * field: stock.availableQty, setValue: stock.availableQty - orderItem.quantity
     * field: stock.lockedQty, setValue: stock.lockedQty + orderItem.quantity
     */
    /**
     * Emits
     * Inventory.StockDeducted
     */
    @Transactional
    public void inventory_DeductStock(Inventory target) {
        if (target == null) {
            throw new IllegalArgumentException("target must not be null");
        }
        if (!(stock.availableQty >= orderItem.quantity)) {
            throw new IllegalStateException("Precondition failed: stock.availableQty >= orderItem.quantity");
        }
        
        // Apply rule RULE-INV-001 (not implemented as rule class missing)
        // enforce postcondition: field: stock.availableQty, setValue: stock.availableQty - orderItem.quantity
        target.setAvailableQty(target.getAvailableQty() - orderItem.getQuantity());
        // enforce postcondition: field: stock.lockedQty, setValue: stock.lockedQty + orderItem.quantity
        target.setLockedQty(target.getLockedQty() + orderItem.getQuantity());
        
        // Event publication hook
        // publish Inventory.StockDeducted
    }


    @Transactional
    public void inventory_RestoreStock(Inventory target) {
        if (target == null) {
            throw new IllegalArgumentException("target must not be null");
        }
    }

}
