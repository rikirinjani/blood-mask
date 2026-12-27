CREATE TABLE `orders` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `order` varchar(20) NOT NULL DEFAULT 'pending',
  status enum('new','paid','shipped') NOT NULL DEFAULT 'new',
  `tags` set('a','b','c') DEFAULT NULL,
  `payload` json DEFAULT NULL,
  `total` decimal(10,2) NOT NULL DEFAULT 0.00,
  `double_total` decimal(10,2) GENERATED ALWAYS AS (`total` * 2) STORED,
  `created` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `user_id` int DEFAULT NULL,
  `note` text,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_order` (`order`),
  KEY `idx_user` (`user_id`),
  FULLTEXT KEY `ft_note` (`note`),
  CONSTRAINT `fk_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL,
  CONSTRAINT `chk_total` CHECK (`total` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
PARTITION BY HASH (`id`) PARTITIONS 4;
INSERT INTO `orders` (`id`,`order`,`status`,`tags`,`payload`,`total`,`user_id`,`note`) VALUES (1,'SYN-1','paid','a,c','{"synthetic": true}',19.99,1,'first');
