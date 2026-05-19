package com.example.demo.service;

import com.example.demo.domain.Order;
import com.example.demo.domain.OrderStatus;
import com.example.demo.event.OrderPaidEvent;
import java.math.BigDecimal;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.retry.annotation.Retryable;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private static final Logger log = LoggerFactory.getLogger(OrderService.class);

    @Autowired
    private ApplicationEventPublisher eventPublisher;

    /**
     * Preconditions
     * status == OrderStatus.DRAFT
     * totalAmount > 0
     * payerName != null
     */
    /**
     * Postconditions
     * status == OrderStatus.PAID
     */
    /**
     * Emits
     * OrderPaidEvent
     */
    @PreAuthorize("hasAnyAuthority('Customer')")
    @Retryable(maxAttempts = 3)
    @Transactional(timeout = 3)
    public void payOrder(Order target) {
        if (target == null) {
            throw new IllegalArgumentException("target must not be null");
        }
        if (!(target.getStatus() == OrderStatus.DRAFT)) {
            throw new IllegalStateException("Precondition failed: status == OrderStatus.DRAFT");
        }
        if (!(target.getTotalAmount().compareTo(BigDecimal.ZERO) > 0)) {
            throw new IllegalStateException("Precondition failed: totalAmount > 0");
        }
        if (!(target.getPayerName() != null)) {
            throw new IllegalStateException("Precondition failed: payerName != null");
        }
        
        // Execute Order business logic. Preconditions: status == OrderStatus.DRAFT; totalAmount > 0; payerName != null. Postconditions: status == OrderStatus.PAID. Publish events: OrderPaidEvent.
        log.debug("Processing payment for order {}", target.getId());
        
        target.setStatus(OrderStatus.PAID);
        
        // Publish OrderPaidEvent
        eventPublisher.publishEvent(new OrderPaidEvent(this, target));
        
        // Event publication hook
        // publish OrderPaidEvent
    }


    @PreAuthorize("hasAnyAuthority('Customer')")
    @Transactional
    public void viewOrder(Order target) {
        if (target == null) {
            throw new IllegalArgumentException("target must not be null");
        }
        
        // 查询订单，并将订单的敏感信息（如 payerName）做脱敏处理后返回 DTO。
        log.debug("Viewing order: id={}, totalAmount={}", target.getId(), target.getTotalAmount());
        String maskedPayerName = target.getPayerName() != null 
            ? target.getPayerName().replaceAll(".", "*") 
            : null;
        log.info("Order details: id={}, maskedPayerName={}, totalAmount={}", 
                 target.getId(), maskedPayerName, target.getTotalAmount());
        // 脱敏后的数据已记录到日志，实际应用中可返回 DTO（方法签名已固定为 void，故仅输出日志）
    }
}
