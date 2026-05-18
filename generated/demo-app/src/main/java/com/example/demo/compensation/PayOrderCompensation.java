package com.example.demo.compensation;

import com.example.demo.domain.Order;
import com.example.demo.domain.OrderStatus;
import com.example.demo.repository.OrderRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

import java.util.List;

@Component
public class PayOrderCompensation {

    @Autowired
    private OrderRepository orderRepository;

    /**
     * On Failure
     * RefundPayment
     * RestoreOrderState
     */
    public void compensatePayOrder() {
        // compensation action: RefundPayment
        // 实际场景中可调用退款服务，此处仅模拟
        // compensation action: RestoreOrderState
        List<Order> paidOrders = orderRepository.findByStatus(OrderStatus.PAID);
        if (!paidOrders.isEmpty()) {
            Order order = paidOrders.get(0);
            order.setStatus(OrderStatus.DRAFT);
            orderRepository.save(order);
        }
    }
}
