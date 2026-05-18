package com.example.demo.compensation;

import com.example.demo.domain.Enum;
import com.example.demo.domain.Order;
import com.example.demo.repository.OrderRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

@Component
public class Order_ConfirmPaymentCompensation {

    @Autowired
    private OrderRepository orderRepository;

    /**
     * On Failure
     * Order_ReversePayment
     */
    public void compensateOrder_ConfirmPayment() {
        // 补偿操作：反向支付（假设订单ID为1，实际应由调用方传入）
        Long orderId = 1L;
        Order order = orderRepository.findById(orderId).orElse(null);
        if (order != null && order.getStatus() == Enum.已支付) {
            order.setStatus(Enum.待支付);
            orderRepository.save(order);
            // 此处应补充释放库存逻辑，但由于缺少关联信息，暂略
        }
    }
}
