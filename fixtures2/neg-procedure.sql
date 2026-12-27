USE `synthetic`;
CREATE TABLE `t` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES (1,'zed@example.test');
DELIMITER $$
CREATE PROCEDURE `p`() BEGIN SELECT 'zed@example.test'; END$$
DELIMITER ;
