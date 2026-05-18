package com.example.demo.controller;

import com.example.demo.domain.Order;
import com.example.demo.repository.OrderRepository;
import com.example.demo.service.OrderService;
import com.example.demo.workflow.UC_ORDER_003Orchestrator;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @Autowired
    private OrderRepository repository;
    @Autowired
    private OrderService service;
    @Autowired
    private UC_ORDER_003Orchestrator uC_ORDER_003Orchestrator;

    @PostMapping("/{id}/order_ConfirmPayment")
    public ResponseEntity<Void> order_ConfirmPayment(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        service.order_ConfirmPayment(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/notification_SendPaymentSuccess")
    public ResponseEntity<Void> notification_SendPaymentSuccess(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        service.notification_SendPaymentSuccess(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/order_TriggerFulfillment")
    public ResponseEntity<Void> order_TriggerFulfillment(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        service.order_TriggerFulfillment(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/order_PendingRiskReview")
    public ResponseEntity<Void> order_PendingRiskReview(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        service.order_PendingRiskReview(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/order_Cancel")
    public ResponseEntity<Void> order_Cancel(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        service.order_Cancel(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/order_ReversePayment")
    public ResponseEntity<Void> order_ReversePayment(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        service.order_ReversePayment(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/logistics_CreateShipment")
    public ResponseEntity<Void> logistics_CreateShipment(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        service.logistics_CreateShipment(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }

    @PostMapping("/{id}/scenario/uC_ORDER_003")
    public ResponseEntity<Void> uC_ORDER_003(@PathVariable Long id) {
        Order target = repository.findById(id).orElseThrow(() -> new RuntimeException("Order not found"));
        uC_ORDER_003Orchestrator.uC_ORDER_003(target);
        repository.save(target);
        return ResponseEntity.ok().build();
    }
}
