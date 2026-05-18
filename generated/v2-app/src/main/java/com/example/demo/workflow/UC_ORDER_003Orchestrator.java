package com.example.demo.workflow;

import com.example.demo.domain.Inventory;
import com.example.demo.domain.Order;
import com.example.demo.service.InventoryService;
import com.example.demo.service.OrderService;
import org.springframework.stereotype.Component;

@Component
public class UC_ORDER_003Orchestrator {

    private final OrderService orderService;
    private final InventoryService inventoryService;
    public UC_ORDER_003Orchestrator(OrderService orderService, InventoryService inventoryService) {
        this.orderService = orderService;
        this.inventoryService = inventoryService;
    }

    /**
     * Steps
     * Order_ConfirmPayment
     * Inventory_DeductStock
     * Notification_SendPaymentSuccess
     * Order_TriggerFulfillment
     */
    /**
     * Compensation
     * COMP-UC-ORDER-003
     */
    public void uC_ORDER_003(Order order, Inventory inventory) {
        orderService.order_ConfirmPayment(order);
        inventoryService.inventory_DeductStock(inventory);
    }
}
