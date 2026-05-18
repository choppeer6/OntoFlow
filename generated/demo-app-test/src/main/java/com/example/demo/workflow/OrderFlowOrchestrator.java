package com.example.demo.workflow;

import com.example.demo.domain.Order;
import com.example.demo.service.OrderService;
import org.springframework.stereotype.Component;

@Component
public class OrderFlowOrchestrator {

    private final OrderService orderService;
    public OrderFlowOrchestrator(OrderService orderService) {
        this.orderService = orderService;
    }

    /**
     * Steps
     * PayOrder
     */
    /**
     * Compensation
     * RefundPayment
     */
    public void orderFlow(Order order) {
        orderService.payOrder(order);
    }
}
