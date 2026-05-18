package com.example.demo.service;

import com.example.demo.domain.Order;
import com.example.demo.domain.OrderStatus;
import com.example.demo.dto.OrderDTO;
import java.math.BigDecimal;
import org.springframework.retry.annotation.Retryable;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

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
        target.setStatus(OrderStatus.PAID);
        
        // Event publication hook
        // publish OrderPaidEvent
    }


    @PreAuthorize("hasAnyAuthority('Customer')")
    @Transactional
    public OrderDTO viewOrder(Order target) {
        if (target == null) {
            throw new IllegalArgumentException("target must not be null");
        }
        
        // 脱敏处理 payerName
        String originalName = target.getPayerName();
        String maskedName = null;
        if (originalName != null && originalName.length() > 1) {
            maskedName = originalName.charAt(0) + "***" + originalName.charAt(originalName.length() - 1);
        } else if (originalName != null) {
            maskedName = originalName.charAt(0) + "***";
        } else {
            maskedName = "***";
        }

        // 构建 DTO 并返回
        OrderDTO dto = new OrderDTO();
        dto.setId(target.getId());
        dto.setStatus(target.getStatus());
        dto.setTotalAmount(target.getTotalAmount());
        dto.setCreatedAt(target.getCreatedAt());
        dto.setPayerName(maskedName);
        return dto;
    }

}
